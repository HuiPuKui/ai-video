"""
EP03 Terraria Reality Anomaly Archive #03 — 3 Master Environment Scenes Builder (V2 Photoreal Craft)
Blender: 5.0+ (Tested on Blender 5.3.1, EEVEE, AgX)

Generates 3 standalone, packed, ready-to-preview `.blend` environment masters
using real 2K CC0 PBR maps (`rock_face_03`, `rusty_metal_02`, `brown_mud_rocks_01`)
and ZERO wooden mine beams / ZERO horizontal mine cart rails (100% distinct from EP02!):
  1. episodes/terraria-archive-03-boc/master_crimson_cavern_v1.blend
  2. episodes/terraria-archive-03-boc/master_elevator_shaft_v1.blend
  3. episodes/terraria-archive-03-boc/master_surface_headframe_v1.blend
"""

import math
import os
import random
import sys
import bpy
import bmesh
from mathutils import Euler, Matrix, Vector

_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
if _THIS_DIR not in sys.path:
    sys.path.insert(0, _THIS_DIR)

import build_laochen_and_props as lcp

EP_DIR = os.path.dirname(_THIS_DIR)
REPO_ROOT = os.path.dirname(os.path.dirname(EP_DIR))
TEX_SHARED = os.path.join(REPO_ROOT, "episodes", "terraria-archive-02-eow", "textures_shared")
PREVIEW_DIR = os.path.join(EP_DIR, "previews")

MODELS_DIR = os.path.join(EP_DIR, "models")
os.makedirs(MODELS_DIR, exist_ok=True)
OUT_CAVERN = os.path.join(MODELS_DIR, "master_crimson_cavern_v1.blend")
OUT_SHAFT = os.path.join(MODELS_DIR, "master_elevator_shaft_v1.blend")
OUT_SURFACE = os.path.join(MODELS_DIR, "master_surface_headframe_v1.blend")


# ---------------------------------------------------------------------------
# Real 2K CC0 PBR Loader & Organic Domain-Warped Horror Shaders
# ---------------------------------------------------------------------------
def _load_img(name, filename, colorspace="sRGB"):
    path = os.path.join(TEX_SHARED, filename)
    if not os.path.exists(path):
        print(f"  [WARN] Missing shared texture: {path}")
        return None
    img = bpy.data.images.get(name)
    if img is None:
        img = bpy.data.images.load(path, check_existing=True)
        img.name = name
    try:
        img.colorspace_settings.name = colorspace
    except Exception:
        pass
    return img


def _build_warped_organic_veins(nt, vec_in, vein_scale=2.2, warp_scale=2.6, warp_amt=0.42, edge_thin=0.055):
    """
    Domain-warped biological capillary/vein mask (NO geometric sci-fi honeycombs!).
    Warps coordinates with multi-octave 3D noise before Voronoi Edge + clusters veins organically.
    """
    nz_warp = nt.nodes.new("ShaderNodeTexNoise")
    nz_warp.inputs["Scale"].default_value = warp_scale
    nz_warp.inputs["Detail"].default_value = 8.0
    nz_warp.inputs["Roughness"].default_value = 0.72
    nz_warp.inputs["Distortion"].default_value = 0.85
    nt.links.new(vec_in, nz_warp.inputs["Vector"])

    # Mix original coords with noise color to warp space organically
    v_mix = nt.nodes.new("ShaderNodeMix")
    v_mix.data_type = 'VECTOR'
    v_mix.inputs["Factor"].default_value = warp_amt
    nt.links.new(vec_in, v_mix.inputs["A"])
    nt.links.new(nz_warp.outputs["Color"], v_mix.inputs["B"])

    vor = nt.nodes.new("ShaderNodeTexVoronoi")
    vor.feature = 'DISTANCE_TO_EDGE'
    vor.inputs["Scale"].default_value = vein_scale
    nt.links.new(v_mix.outputs["Result"], vor.inputs["Vector"])

    # Thin organic capillary lines
    cr_v = nt.nodes.new("ShaderNodeValToRGB")
    cr_v.color_ramp.elements[0].position = 0.00
    cr_v.color_ramp.elements[0].color = (1.0, 1.0, 1.0, 1.0)
    cr_v.color_ramp.elements[1].position = edge_thin
    cr_v.color_ramp.elements[1].color = (0.0, 0.0, 0.0, 1.0)
    nt.links.new(vor.outputs["Distance"], cr_v.inputs["Fac"])

    # Cluster mask so veins form irregular biological patches rather than uniform walls!
    nz_cl = nt.nodes.new("ShaderNodeTexNoise")
    nz_cl.inputs["Scale"].default_value = warp_scale * 0.45
    nz_cl.inputs["Detail"].default_value = 4.0
    nt.links.new(vec_in, nz_cl.inputs["Vector"])
    cr_cl = nt.nodes.new("ShaderNodeValToRGB")
    cr_cl.color_ramp.elements[0].position = 0.36
    cr_cl.color_ramp.elements[0].color = (0.15, 0.15, 0.15, 1.0)
    cr_cl.color_ramp.elements[1].position = 0.68
    cr_cl.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)
    nt.links.new(nz_cl.outputs["Fac"], cr_cl.inputs["Fac"])

    m_out = nt.nodes.new("ShaderNodeMath")
    m_out.operation = 'MULTIPLY'
    nt.links.new(cr_v.outputs["Color"], m_out.inputs[0])
    nt.links.new(cr_cl.outputs["Color"], m_out.inputs[1])
    return m_out.outputs["Value"], nz_warp.outputs["Fac"]


def make_crimson_fleshrock_mat(name="EP03_CrimsonFleshRock_Mat", scale=0.22, wet=True, vein_glow=0.35):
    """Photoreal wet dark obsidian-crimson cavern flesh-rock (real 2K rock_face_03 PBR + domain-warped organic veins)."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree; nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Specular IOR Level"].default_value = 0.62 if wet else 0.42
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.22 if wet else 0.08
        bsdf.inputs["Coat Roughness"].default_value = 0.34
    if "Subsurface Weight" in bsdf.inputs:
        bsdf.inputs["Subsurface Weight"].default_value = 0.14
        bsdf.inputs["Subsurface Radius"].default_value = (0.85, 0.10, 0.08)

    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (scale, scale, scale)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])

    diff_img = _load_img("rock_face_03_Diffuse.jpg", "rock_face_03_Diffuse.jpg", "sRGB")
    rough_img = _load_img("rock_face_03_Rough.jpg", "rock_face_03_Rough.jpg", "Non-Color")
    nor_img = _load_img("rock_face_03_nor_gl.jpg", "rock_face_03_nor_gl.jpg", "Non-Color")

    vein_mask, nz_fac = _build_warped_organic_veins(nt, mp.outputs["Vector"], vein_scale=1.9, warp_scale=2.2, warp_amt=0.45, edge_thin=0.065)

    # Dark obsidian-blood fleshy rock color variation
    cr_col = nt.nodes.new("ShaderNodeValToRGB")
    cr_col.color_ramp.elements[0].position = 0.28
    cr_col.color_ramp.elements[0].color = lcp.hex_rgba("#1A070A")
    cr_col.color_ramp.elements[1].position = 0.72
    cr_col.color_ramp.elements[1].color = lcp.hex_rgba("#521218")
    nt.links.new(nz_fac, cr_col.inputs["Fac"])

    if diff_img:
        t_d = nt.nodes.new("ShaderNodeTexImage")
        t_d.image = diff_img; t_d.projection = 'BOX'; t_d.projection_blend = 0.35
        nt.links.new(mp.outputs["Vector"], t_d.inputs["Vector"])
        m_mul = nt.nodes.new("ShaderNodeMix")
        m_mul.data_type = 'RGBA'; m_mul.blend_type = 'MULTIPLY'; m_mul.inputs["Factor"].default_value = 0.90
        nt.links.new(cr_col.outputs["Color"], m_mul.inputs["A"])
        nt.links.new(t_d.outputs["Color"], m_mul.inputs["B"])
        base_col_out = m_mul.outputs["Result"]
    else:
        base_col_out = cr_col.outputs["Color"]

    # Dark arterial veins blended cleanly into rock crevices
    m_vcol = nt.nodes.new("ShaderNodeMix"); m_vcol.data_type = 'RGBA'
    nt.links.new(vein_mask, m_vcol.inputs["Factor"])
    nt.links.new(base_col_out, m_vcol.inputs["A"])
    m_vcol.inputs["B"].default_value = lcp.hex_rgba("#7A1216")
    nt.links.new(m_vcol.outputs["Result"], bsdf.inputs["Base Color"])

    # Restrained organic inner crimson glow inside deep veins (horror realism, zero neon grid!)
    bsdf.inputs["Emission Color"].default_value = lcp.hex_rgba("#B81D12")
    em_mul = nt.nodes.new("ShaderNodeMath"); em_mul.operation = 'MULTIPLY'
    em_mul.inputs[1].default_value = vein_glow
    nt.links.new(vein_mask, em_mul.inputs[0])
    nt.links.new(em_mul.outputs["Value"], bsdf.inputs["Emission Strength"])

    # Damp glistening rock roughness (0.24..0.64 -> crisp micro-highlights, zero plastic mirror!)
    r_map = nt.nodes.new("ShaderNodeMapRange")
    r_map.inputs["To Min"].default_value = 0.24 if wet else 0.58
    r_map.inputs["To Max"].default_value = 0.64 if wet else 0.90
    if rough_img:
        t_r = nt.nodes.new("ShaderNodeTexImage")
        t_r.image = rough_img; t_r.projection = 'BOX'; t_r.projection_blend = 0.35
        nt.links.new(mp.outputs["Vector"], t_r.inputs["Vector"])
        nt.links.new(t_r.outputs["Color"], r_map.inputs["Value"])
    else:
        nt.links.new(nz_fac, r_map.inputs["Value"])
    nt.links.new(r_map.outputs["Result"], bsdf.inputs["Roughness"])

    # Strong 2K rock normal map + raised organic vein bump!
    bmp = nt.nodes.new("ShaderNodeBump")
    bmp.inputs["Strength"].default_value = 0.55; bmp.inputs["Distance"].default_value = 0.04
    nt.links.new(vein_mask, bmp.inputs["Height"])
    if nor_img:
        t_n = nt.nodes.new("ShaderNodeTexImage")
        t_n.image = nor_img; t_n.projection = 'BOX'; t_n.projection_blend = 0.35
        nt.links.new(mp.outputs["Vector"], t_n.inputs["Vector"])
        nmap = nt.nodes.new("ShaderNodeNormalMap"); nmap.inputs["Strength"].default_value = 1.05
        nt.links.new(t_n.outputs["Color"], nmap.inputs["Color"])
        nt.links.new(nmap.outputs["Normal"], bmp.inputs["Normal"])
    nt.links.new(bmp.outputs["Normal"], bsdf.inputs["Normal"])

    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def make_wet_bloodmud_mat(name="EP03_WetBloodMud_Mat"):
    """Real 2K brown_mud_rocks_01 wet cavern floor with broken puddle reflections (no flat mirror circles!)."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.45
        bsdf.inputs["Coat Roughness"].default_value = 0.20

    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (0.38, 0.38, 0.38)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])

    diff_img = _load_img("brown_mud_rocks_01_Diffuse.jpg", "brown_mud_rocks_01_Diffuse.jpg", "sRGB")
    rough_img = _load_img("brown_mud_rocks_01_Rough.jpg", "brown_mud_rocks_01_Rough.jpg", "Non-Color")
    nor_img = _load_img("brown_mud_rocks_01_nor_gl.jpg", "brown_mud_rocks_01_nor_gl.jpg", "Non-Color")

    if diff_img:
        t_d = nt.nodes.new("ShaderNodeTexImage")
        t_d.image = diff_img; t_d.projection = 'BOX'; t_d.projection_blend = 0.25
        nt.links.new(mp.outputs["Vector"], t_d.inputs["Vector"])
        m_t = nt.nodes.new("ShaderNodeMix"); m_t.data_type = 'RGBA'; m_t.blend_type = 'MULTIPLY'
        m_t.inputs["Factor"].default_value = 0.78
        nt.links.new(t_d.outputs["Color"], m_t.inputs["A"])
        m_t.inputs["B"].default_value = lcp.hex_rgba("#4C181A")
        nt.links.new(m_t.outputs["Result"], bsdf.inputs["Base Color"])
    else:
        bsdf.inputs["Base Color"].default_value = lcp.hex_rgba("#240A0C")

    rm = nt.nodes.new("ShaderNodeMapRange")
    rm.inputs["To Min"].default_value = 0.20; rm.inputs["To Max"].default_value = 0.68
    if rough_img:
        t_r = nt.nodes.new("ShaderNodeTexImage")
        t_r.image = rough_img; t_r.projection = 'BOX'; t_r.projection_blend = 0.25
        nt.links.new(mp.outputs["Vector"], t_r.inputs["Vector"])
        nt.links.new(t_r.outputs["Color"], rm.inputs["Value"])
    else:
        rm.inputs["Value"].default_value = 0.40
    nt.links.new(rm.outputs["Result"], bsdf.inputs["Roughness"])

    if nor_img:
        t_n = nt.nodes.new("ShaderNodeTexImage")
        t_n.image = nor_img; t_n.projection = 'BOX'; t_n.projection_blend = 0.25
        nt.links.new(mp.outputs["Vector"], t_n.inputs["Vector"])
        nmap = nt.nodes.new("ShaderNodeNormalMap"); nmap.inputs["Strength"].default_value = 1.0
        nt.links.new(t_n.outputs["Color"], nmap.inputs["Color"])
        nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def make_industrial_steel_mat(name="EP03_RustySteel_Mat", tint="#555C66", metallic=0.82, rough_bias=0.44):
    """Real 2K rusty_metal_02 triplanar industrial steel shader for elevator cage & headframe."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Metallic"].default_value = metallic
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.22
        bsdf.inputs["Coat Roughness"].default_value = 0.26

    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (0.55, 0.55, 0.55)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])

    diff_img = _load_img("rusty_metal_02_Diffuse.jpg", "rusty_metal_02_Diffuse.jpg", "sRGB")
    rough_img = _load_img("rusty_metal_02_Rough.jpg", "rusty_metal_02_Rough.jpg", "Non-Color")
    nor_img = _load_img("rusty_metal_02_nor_gl.jpg", "rusty_metal_02_nor_gl.jpg", "Non-Color")

    if diff_img:
        t_d = nt.nodes.new("ShaderNodeTexImage")
        t_d.image = diff_img; t_d.projection = 'BOX'; t_d.projection_blend = 0.25
        nt.links.new(mp.outputs["Vector"], t_d.inputs["Vector"])
        m_c = nt.nodes.new("ShaderNodeMix"); m_c.data_type = 'RGBA'; m_c.blend_type = 'MULTIPLY'
        m_c.inputs["Factor"].default_value = 0.72
        nt.links.new(t_d.outputs["Color"], m_c.inputs["A"])
        m_c.inputs["B"].default_value = lcp.hex_rgba(tint)
        nt.links.new(m_c.outputs["Result"], bsdf.inputs["Base Color"])
    else:
        bsdf.inputs["Base Color"].default_value = lcp.hex_rgba(tint)

    if rough_img:
        t_r = nt.nodes.new("ShaderNodeTexImage")
        t_r.image = rough_img; t_r.projection = 'BOX'; t_r.projection_blend = 0.25
        nt.links.new(mp.outputs["Vector"], t_r.inputs["Vector"])
        rm = nt.nodes.new("ShaderNodeMapRange")
        rm.inputs["To Min"].default_value = max(0.18, rough_bias - 0.16)
        rm.inputs["To Max"].default_value = min(0.88, rough_bias + 0.24)
        nt.links.new(t_r.outputs["Color"], rm.inputs["Value"])
        nt.links.new(rm.outputs["Result"], bsdf.inputs["Roughness"])
    else:
        bsdf.inputs["Roughness"].default_value = rough_bias

    if nor_img:
        t_n = nt.nodes.new("ShaderNodeTexImage")
        t_n.image = nor_img; t_n.projection = 'BOX'; t_n.projection_blend = 0.25
        nt.links.new(mp.outputs["Vector"], t_n.inputs["Vector"])
        nmap = nt.nodes.new("ShaderNodeNormalMap"); nmap.inputs["Strength"].default_value = 0.65
        nt.links.new(t_n.outputs["Color"], nmap.inputs["Color"])
        nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def make_shaft_biomeswitch_mat(name="EP03_ShaftWall_BiomeSwitch_Mat"):
    """
    Scene B Vertical Shaft Shader with keyframeable `Shaft_Concrete_Blend` (0.0 -> 1.0):
      0.0 = Deep Crimson wet photo-rock + organic domain-warped dark-blood veins (-58m .. -38m)
      1.0 = Cold damp grey concrete liner rings (-38m .. 0m clean zone -> Boss despawns!)
    """
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")

    val_blend = nt.nodes.new("ShaderNodeValue")
    val_blend.name = "Shaft_Concrete_Blend"
    val_blend.label = "Shaft_Concrete_Blend (0=Crimson, 1=Concrete)"
    val_blend.outputs[0].default_value = 0.0

    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (0.24, 0.24, 0.24)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])

    diff_img = _load_img("rock_face_03_Diffuse.jpg", "rock_face_03_Diffuse.jpg", "sRGB")
    nor_img = _load_img("rock_face_03_nor_gl.jpg", "rock_face_03_nor_gl.jpg", "Non-Color")

    vein_mask, _ = _build_warped_organic_veins(nt, mp.outputs["Vector"], vein_scale=1.8, warp_scale=2.2, warp_amt=0.48, edge_thin=0.06)

    # Horizontal concrete liner formwork seams
    wav = nt.nodes.new("ShaderNodeTexWave"); wav.wave_type = 'BANDS'; wav.bands_direction = 'Z'
    wav.inputs["Scale"].default_value = 0.90; wav.inputs["Distortion"].default_value = 0.35
    nt.links.new(tc.outputs["Object"], wav.inputs["Vector"])

    # Crimson base vs Cold Grey Concrete base
    m_crimson = nt.nodes.new("ShaderNodeMix"); m_crimson.data_type = 'RGBA'
    nt.links.new(vein_mask, m_crimson.inputs["Factor"])
    m_crimson.inputs["A"].default_value = lcp.hex_rgba("#26080C")
    m_crimson.inputs["B"].default_value = lcp.hex_rgba("#8E151B")

    m_conc = nt.nodes.new("ShaderNodeMix"); m_conc.data_type = 'RGBA'
    nt.links.new(wav.outputs["Fac"], m_conc.inputs["Factor"])
    m_conc.inputs["A"].default_value = lcp.hex_rgba("#38424E")
    m_conc.inputs["B"].default_value = lcp.hex_rgba("#5A6674")

    m_biome = nt.nodes.new("ShaderNodeMix"); m_biome.data_type = 'RGBA'
    nt.links.new(val_blend.outputs[0], m_biome.inputs["Factor"])
    nt.links.new(m_crimson.outputs["Result"], m_biome.inputs["A"])
    nt.links.new(m_conc.outputs["Result"], m_biome.inputs["B"])

    if diff_img:
        t_d = nt.nodes.new("ShaderNodeTexImage")
        t_d.image = diff_img; t_d.projection = 'BOX'; t_d.projection_blend = 0.3
        nt.links.new(mp.outputs["Vector"], t_d.inputs["Vector"])
        m_mul = nt.nodes.new("ShaderNodeMix"); m_mul.data_type = 'RGBA'; m_mul.blend_type = 'MULTIPLY'
        m_mul.inputs["Factor"].default_value = 0.78
        nt.links.new(m_biome.outputs["Result"], m_mul.inputs["A"])
        nt.links.new(t_d.outputs["Color"], m_mul.inputs["B"])
        nt.links.new(m_mul.outputs["Result"], bsdf.inputs["Base Color"])
    else:
        nt.links.new(m_biome.outputs["Result"], bsdf.inputs["Base Color"])

    # Organic vein emission fades cleanly to 0 as concrete takes over!
    inv = nt.nodes.new("ShaderNodeMath"); inv.operation = 'SUBTRACT'; inv.inputs[0].default_value = 1.0
    nt.links.new(val_blend.outputs[0], inv.inputs[1])
    em1 = nt.nodes.new("ShaderNodeMath"); em1.operation = 'MULTIPLY'
    nt.links.new(vein_mask, em1.inputs[0])
    nt.links.new(inv.outputs["Value"], em1.inputs[1])
    em2 = nt.nodes.new("ShaderNodeMath"); em2.operation = 'MULTIPLY'; em2.inputs[1].default_value = 0.55
    nt.links.new(em1.outputs["Value"], em2.inputs[0])
    bsdf.inputs["Emission Color"].default_value = lcp.hex_rgba("#C82014")
    nt.links.new(em2.outputs["Value"], bsdf.inputs["Emission Strength"])

    rm = nt.nodes.new("ShaderNodeMapRange")
    rm.inputs["To Min"].default_value = 0.30; rm.inputs["To Max"].default_value = 0.62
    nt.links.new(val_blend.outputs[0], rm.inputs["Value"])
    nt.links.new(rm.outputs["Result"], bsdf.inputs["Roughness"])

    if nor_img:
        t_n = nt.nodes.new("ShaderNodeTexImage")
        t_n.image = nor_img; t_n.projection = 'BOX'; t_n.projection_blend = 0.3
        nt.links.new(mp.outputs["Vector"], t_n.inputs["Vector"])
        nmap = nt.nodes.new("ShaderNodeNormalMap"); nmap.inputs["Strength"].default_value = 0.95
        nt.links.new(t_n.outputs["Color"], nmap.inputs["Color"])
        nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat, val_blend


def make_surface_crimson_spread_mat(name="EP03_SurfaceConcrete_Infect_Mat", center=(0.16, -1.52, -0.05)):
    """
    Scene C Rain-Wet Concrete Collar with keyframeable `Crimson_Spread_Factor` (0.0 -> 1.0):
    Drives realistic domain-warped dark-blood biological root tendrils creeping radially across wet concrete!
    """
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.58
        bsdf.inputs["Coat Roughness"].default_value = 0.14

    val_sp = nt.nodes.new("ShaderNodeValue")
    val_sp.name = "Crimson_Spread_Factor"
    val_sp.label = "Crimson_Spread_Factor (0=Clean, 1=Infected)"
    val_sp.outputs[0].default_value = 0.78

    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp_c = nt.nodes.new("ShaderNodeMapping"); mp_c.inputs["Scale"].default_value = (0.45, 0.45, 0.45)
    nt.links.new(tc.outputs["Object"], mp_c.inputs["Vector"])

    diff_img = _load_img("rock_face_03_Diffuse.jpg", "rock_face_03_Diffuse.jpg", "sRGB")
    nor_img = _load_img("rock_face_03_nor_gl.jpg", "rock_face_03_nor_gl.jpg", "Non-Color")

    # Distance from the 3 Tissue Samples cluster
    vec_dist = nt.nodes.new("ShaderNodeVectorMath"); vec_dist.operation = 'DISTANCE'
    vec_dist.inputs[1].default_value = center
    nt.links.new(tc.outputs["Object"], vec_dist.inputs[0])

    # Heavily domain-warped branching biological root tendrils (NOT straight Voronoi polygons!)
    vein_mask, nz_w = _build_warped_organic_veins(nt, tc.outputs["Object"], vein_scale=2.4, warp_scale=2.8, warp_amt=0.52, edge_thin=0.075)

    # Effective spread radius = Crimson_Spread_Factor * 2.8m, warped by organic noise
    rad = nt.nodes.new("ShaderNodeMath"); rad.operation = 'MULTIPLY'; rad.inputs[1].default_value = 2.8
    nt.links.new(val_sp.outputs[0], rad.inputs[0])

    n_warp = nt.nodes.new("ShaderNodeMath"); n_warp.operation = 'MULTIPLY'; n_warp.inputs[1].default_value = 0.95
    nt.links.new(nz_w, n_warp.inputs[0])
    d_mod = nt.nodes.new("ShaderNodeMath"); d_mod.operation = 'SUBTRACT'
    nt.links.new(vec_dist.outputs["Value"], d_mod.inputs[0])
    nt.links.new(n_warp.outputs["Value"], d_mod.inputs[1])

    sub_r = nt.nodes.new("ShaderNodeMath"); sub_r.operation = 'SUBTRACT'
    nt.links.new(rad.outputs["Value"], sub_r.inputs[0])
    nt.links.new(d_mod.outputs["Value"], sub_r.inputs[1])
    cr_rad = nt.nodes.new("ShaderNodeValToRGB")
    cr_rad.color_ramp.elements[0].position = 0.00; cr_rad.color_ramp.elements[0].color = (0, 0, 0, 1)
    cr_rad.color_ramp.elements[1].position = 0.55; cr_rad.color_ramp.elements[1].color = (1, 1, 1, 1)
    nt.links.new(sub_r.outputs["Value"], cr_rad.inputs["Fac"])

    # Branching organic veins inside growth zone
    inf_veins = nt.nodes.new("ShaderNodeMath"); inf_veins.operation = 'MULTIPLY'
    nt.links.new(cr_rad.outputs["Color"], inf_veins.inputs[0])
    nt.links.new(vein_mask, inf_veins.inputs[1])

    # Dark fleshy ooze core directly beneath the 3 samples (<0.42m)
    cr_core = nt.nodes.new("ShaderNodeValToRGB")
    cr_core.color_ramp.elements[0].position = 0.00; cr_core.color_ramp.elements[0].color = (1, 1, 1, 1)
    cr_core.color_ramp.elements[1].position = 0.55; cr_core.color_ramp.elements[1].color = (0, 0, 0, 1)
    nt.links.new(vec_dist.outputs["Value"], cr_core.inputs["Fac"])
    core_sc = nt.nodes.new("ShaderNodeMath"); core_sc.operation = 'MULTIPLY'
    nt.links.new(cr_core.outputs["Color"], core_sc.inputs[0])
    nt.links.new(val_sp.outputs[0], core_sc.inputs[1])

    tot_inf = nt.nodes.new("ShaderNodeMath"); tot_inf.operation = 'MAXIMUM'
    nt.links.new(inf_veins.outputs["Value"], tot_inf.inputs[0])
    nt.links.new(core_sc.outputs["Value"], tot_inf.inputs[1])

    # Wet rain-darkened industrial concrete base (real rock_face_03 micro-grain)
    if diff_img:
        t_d = nt.nodes.new("ShaderNodeTexImage")
        t_d.image = diff_img; t_d.projection = 'BOX'; t_d.projection_blend = 0.25
        nt.links.new(mp_c.outputs["Vector"], t_d.inputs["Vector"])
        m_cc = nt.nodes.new("ShaderNodeMix"); m_cc.data_type = 'RGBA'; m_cc.blend_type = 'MULTIPLY'
        m_cc.inputs["Factor"].default_value = 0.85
        nt.links.new(t_d.outputs["Color"], m_cc.inputs["A"])
        m_cc.inputs["B"].default_value = lcp.hex_rgba("#2D343E")
        conc_col = m_cc.outputs["Result"]
    else:
        conc_col = None

    m_col = nt.nodes.new("ShaderNodeMix"); m_col.data_type = 'RGBA'
    nt.links.new(tot_inf.outputs["Value"], m_col.inputs["Factor"])
    if conc_col:
        nt.links.new(conc_col, m_col.inputs["A"])
    else:
        m_col.inputs["A"].default_value = lcp.hex_rgba("#262D36")
    m_col.inputs["B"].default_value = lcp.hex_rgba("#4C060B")
    nt.links.new(m_col.outputs["Result"], bsdf.inputs["Base Color"])

    # Subtle pulsing dark-ember inner glow inside spreading tendrils (NOT blown-out neon!)
    bsdf.inputs["Emission Color"].default_value = lcp.hex_rgba("#CC1E10")
    em_s = nt.nodes.new("ShaderNodeMath"); em_s.operation = 'MULTIPLY'; em_s.inputs[1].default_value = 1.05
    nt.links.new(inf_veins.outputs["Value"], em_s.inputs[0])
    nt.links.new(em_s.outputs["Value"], bsdf.inputs["Emission Strength"])

    # Wet rain puddles vs damp concrete (0.14..0.52)
    cr_rg = nt.nodes.new("ShaderNodeValToRGB")
    cr_rg.color_ramp.elements[0].position = 0.34; cr_rg.color_ramp.elements[0].color = (0.14, 0.14, 0.14, 1)
    cr_rg.color_ramp.elements[1].position = 0.66; cr_rg.color_ramp.elements[1].color = (0.52, 0.52, 0.52, 1)
    nt.links.new(nz_w, cr_rg.inputs["Fac"])
    nt.links.new(cr_rg.outputs["Color"], bsdf.inputs["Roughness"])

    # Raised glistening organic root-tendril relief + subtle concrete grain!
    bmp2 = nt.nodes.new("ShaderNodeBump"); bmp2.inputs["Strength"].default_value = 0.95; bmp2.inputs["Distance"].default_value = 0.035
    nt.links.new(tot_inf.outputs["Value"], bmp2.inputs["Height"])
    if nor_img:
        t_n = nt.nodes.new("ShaderNodeTexImage")
        t_n.image = nor_img; t_n.projection = 'BOX'; t_n.projection_blend = 0.25
        nt.links.new(mp_c.outputs["Vector"], t_n.inputs["Vector"])
        nmap = nt.nodes.new("ShaderNodeNormalMap"); nmap.inputs["Strength"].default_value = 0.40
        nt.links.new(t_n.outputs["Color"], nmap.inputs["Color"])
        nt.links.new(nmap.outputs["Normal"], bmp2.inputs["Normal"])
    nt.links.new(bmp2.outputs["Normal"], bsdf.inputs["Normal"])

    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat, val_sp


# ---------------------------------------------------------------------------
# Shared Industrial Steel Elevator Cage Builder (Reused in Scene A, B, C!)
# ---------------------------------------------------------------------------
def build_industrial_elevator_cage(col, name="Industrial_Elevator_Cage", origin=(0, 0, 0), rot_z=0.0,
                                   gate_open=0.0, with_sparks=False, with_radar_and_lever=True, animate_lamp=True):
    """
    1998 Industrial Deep-Shaft Steel Elevator Cage (2.36m x 2.36m x 2.58m):
      - Lower 1.00m SOLID BOLTED STEEL BLAST-SHIELD SKIRT (protects from Grenade #1 shrapnel!)
      - Upper 1.55m WIDE-SPACED (28cm) HEAVY SQUARE-TUBE BARS (clear sightline to 4 Phase 2 Brains!)
      - Swinging overhead cool-white explosion-proof cage lamp (`5200K`)
      - Wall-mounted 1998 Bio-Radar (`[!] TARGET LOST`) + bright red Ascent Lever right beside it!
    """
    root = bpy.data.objects.new(name, None)
    col.objects.link(root)
    root.location = origin
    root.rotation_euler = (0.0, 0.0, rot_z)

    mat_frame = make_industrial_steel_mat(f"{name}_FrameSteel_Mat", "#4A525C", metallic=0.84, rough_bias=0.40)
    mat_skirt = make_industrial_steel_mat(f"{name}_BlastSkirt_Mat", "#565B62", metallic=0.76, rough_bias=0.46)
    mat_floor = make_industrial_steel_mat(f"{name}_FloorGrate_Mat", "#383E46", metallic=0.80, rough_bias=0.36)
    mat_haz = lcp.make_pbr_mat(f"{name}_HazardYellow_Mat", "#C88E1A", roughness=0.52, bump_scale=40, bump_strength=0.14)
    mat_red = lcp.make_pbr_mat(f"{name}_LeverRed_Mat", "#D8241A", roughness=0.30, metallic=0.25, coat=0.4)
    mat_lamp = lcp.make_pbr_mat(f"{name}_CageBulb_Mat", "#EAF6FF", roughness=0.1, emission_hex="#E2F4FF", emission_strength=26.0)

    W = 2.36
    H = 2.58
    SKIRT_H = 1.00
    hw = W * 0.5

    # 1. Heavy steel floor deck (Z = -0.05..0.00) + tread ribs + yellow hazard rim
    lcp.add_box(col, f"{name}_FloorDeck", (W, W, 0.05), loc=(0, 0, -0.025), mat=mat_floor, parent=root, bevel=0.006)
    for iy in range(-5, 6):
        lcp.add_box(col, f"{name}_FloorRib_{iy}", (W - 0.14, 0.025, 0.008), loc=(0, iy * 0.20, 0.004), mat=mat_frame, parent=root)
    lcp.add_box(col, f"{name}_HazardSill_Front", (W + 0.02, 0.03, 0.07), loc=(0, -hw - 0.01, 0.035), mat=mat_haz, parent=root, bevel=0.004)
    lcp.add_box(col, f"{name}_HazardSill_Back",  (W + 0.02, 0.03, 0.07), loc=(0,  hw + 0.01, 0.035), mat=mat_haz, parent=root, bevel=0.004)

    # 2. 4 Heavy Corner Steel Angle Posts + Guide-Rail Shoes + Roof Grating + Hoist Crown
    for cx in (-hw, hw):
        for cy in (-hw, hw):
            lcp.add_box(col, f"{name}_CornerPost_{cx:+.1f}_{cy:+.1f}", (0.09, 0.09, H), loc=(cx, cy, H * 0.5), mat=mat_frame, parent=root, bevel=0.006)
            lcp.add_box(col, f"{name}_RailShoe_Bot_{cx:+.1f}_{cy:+.1f}", (0.14, 0.14, 0.16), loc=(cx * 1.05, cy * 1.05, 0.15), mat=mat_frame, parent=root, bevel=0.006)
            lcp.add_box(col, f"{name}_RailShoe_Top_{cx:+.1f}_{cy:+.1f}", (0.14, 0.14, 0.16), loc=(cx * 1.05, cy * 1.05, H - 0.12), mat=mat_frame, parent=root, bevel=0.006)

    lcp.add_box(col, f"{name}_TopBeam_F", (W + 0.08, 0.10, 0.11), loc=(0, -hw, H), mat=mat_frame, parent=root, bevel=0.006)
    lcp.add_box(col, f"{name}_TopBeam_B", (W + 0.08, 0.10, 0.11), loc=(0,  hw, H), mat=mat_frame, parent=root, bevel=0.006)
    lcp.add_box(col, f"{name}_TopBeam_L", (0.10, W + 0.08, 0.11), loc=(-hw, 0, H), mat=mat_frame, parent=root, bevel=0.006)
    lcp.add_box(col, f"{name}_TopBeam_R", (0.10, W + 0.08, 0.11), loc=( hw, 0, H), mat=mat_frame, parent=root, bevel=0.006)
    for k in (-0.8, -0.4, 0.0, 0.4, 0.8):
        lcp.add_box(col, f"{name}_RoofBarX_{k:+.1f}", (W, 0.032, 0.045), loc=(0, k, H + 0.02), mat=mat_frame, parent=root)
        lcp.add_box(col, f"{name}_RoofBarY_{k:+.1f}", (0.032, W, 0.045), loc=(k, 0, H + 0.02), mat=mat_frame, parent=root)
    lcp.add_box(col, f"{name}_HoistCrossbeam", (W + 0.16, 0.14, 0.16), loc=(0, 0, H + 0.12), mat=mat_frame, parent=root, bevel=0.008)
    lcp.add_cyl(col, f"{name}_HoistShackle", 0.08, 0.24, 16, loc=(0, 0, H + 0.26), mat=mat_frame, parent=root)

    # 3. LOWER 1.00m SOLID BOLTED STEEL BLAST-SHIELD SKIRT
    lcp.add_box(col, f"{name}_BlastSkirt_Back",  (W - 0.06, 0.036, SKIRT_H), loc=(0, hw - 0.01, SKIRT_H * 0.5), mat=mat_skirt, parent=root, bevel=0.004)
    lcp.add_box(col, f"{name}_BlastSkirt_Left",  (0.036, W - 0.06, SKIRT_H), loc=(-hw + 0.01, 0, SKIRT_H * 0.5), mat=mat_skirt, parent=root, bevel=0.004)
    lcp.add_box(col, f"{name}_BlastSkirt_Right", (0.036, W - 0.06, SKIRT_H), loc=( hw - 0.01, 0, SKIRT_H * 0.5), mat=mat_skirt, parent=root, bevel=0.004)
    for rz in (SKIRT_H, 1.78):
        lcp.add_box(col, f"{name}_Rail_B_{rz:.2f}", (W, 0.055, 0.048), loc=(0, hw, rz), mat=mat_frame, parent=root, bevel=0.004)
        lcp.add_box(col, f"{name}_Rail_L_{rz:.2f}", (0.055, W, 0.048), loc=(-hw, 0, rz), mat=mat_frame, parent=root, bevel=0.004)
        lcp.add_box(col, f"{name}_Rail_R_{rz:.2f}", (0.055, W, 0.048), loc=( hw, 0, rz), mat=mat_frame, parent=root, bevel=0.004)

    # 4. UPPER 1.55m WIDE-SPACED (28cm) HEAVY SQUARE-TUBE VERTICAL BARS
    bar_h = H - SKIRT_H
    bar_z = SKIRT_H + bar_h * 0.5
    bar_offsets = [-0.84, -0.56, -0.28, 0.0, 0.28, 0.56, 0.84]
    for bo in bar_offsets:
        lcp.add_box(col, f"{name}_Bar_B_{bo:+.2f}", (0.028, 0.028, bar_h), loc=(bo, hw, bar_z), mat=mat_frame, parent=root, bevel=0.003)
        lcp.add_box(col, f"{name}_Bar_L_{bo:+.2f}", (0.028, 0.028, bar_h), loc=(-hw, bo, bar_z), mat=mat_frame, parent=root, bevel=0.003)
        lcp.add_box(col, f"{name}_Bar_R_{bo:+.2f}", (0.028, 0.028, bar_h), loc=( hw, bo, bar_z), mat=mat_frame, parent=root, bevel=0.003)

    # 5. Front Sliding Steel Gate (-Y face)
    gate = bpy.data.objects.new(f"{name}_SlidingGate", None)
    col.objects.link(gate); gate.parent = root
    gate.location = (-gate_open * (W * 0.72), -hw + 0.04, 0.0)
    lcp.add_box(col, f"{name}_Gate_BlastSkirt", (W - 0.14, 0.032, SKIRT_H - 0.04), loc=(0, 0, SKIRT_H * 0.5), mat=mat_skirt, parent=gate, bevel=0.004)
    lcp.add_box(col, f"{name}_Gate_TopRail", (W - 0.12, 0.048, 0.052), loc=(0, 0, H - 0.12), mat=mat_frame, parent=gate, bevel=0.004)
    lcp.add_box(col, f"{name}_Gate_MidRail", (W - 0.12, 0.048, 0.045), loc=(0, 0, SKIRT_H), mat=mat_frame, parent=gate, bevel=0.004)
    lcp.add_box(col, f"{name}_Gate_MidBar",  (W - 0.12, 0.038, 0.038), loc=(0, 0, 1.78), mat=mat_frame, parent=gate, bevel=0.003)
    for bo in bar_offsets:
        lcp.add_box(col, f"{name}_Gate_Bar_{bo:+.2f}", (0.026, 0.026, bar_h - 0.12), loc=(bo, 0, bar_z - 0.06), mat=mat_frame, parent=gate, bevel=0.003)
    lcp.add_cyl(col, f"{name}_Gate_Handle", 0.014, 0.34, 12, loc=(0.86, 0.06, 1.24), mat=mat_haz, parent=gate)

    # 6. Swinging Overhead Explosion-Proof Cool-White Cage Lamp (5200K)
    lamp_piv = bpy.data.objects.new(f"{name}_SwingingLamp", None)
    col.objects.link(lamp_piv); lamp_piv.parent = root
    lamp_piv.location = (0.0, 0.0, H - 0.04)
    lcp.add_cyl(col, f"{name}_LampCord", 0.012, 0.24, 10, loc=(0, 0, -0.12), mat=mat_frame, parent=lamp_piv)
    lcp.add_cyl(col, f"{name}_LampHood", 0.14, 0.08, 16, loc=(0, 0, -0.24), mat=mat_frame, parent=lamp_piv)
    lcp.add_cyl(col, f"{name}_LampGlass", 0.065, 0.16, 16, loc=(0, 0, -0.34), mat=mat_lamp, parent=lamp_piv)
    for lz in (-0.30, -0.38):
        bpy.ops.mesh.primitive_torus_add(major_radius=0.082, minor_radius=0.005, location=(0, 0, lz))
        rg = bpy.context.active_object; rg.name = f"{name}_LampWire_{lz:.2f}"
        rg.data.materials.append(mat_frame); lcp.link_exclusive(rg, col); rg.parent = lamp_piv
    ld = bpy.data.lights.new(f"{name}_CagePointLight", type='POINT')
    ld.energy = 135.0; ld.color = (0.84, 0.94, 1.0); ld.shadow_soft_size = 0.18
    lo = bpy.data.objects.new(f"{name}_CagePointLight", ld)
    col.objects.link(lo); lo.parent = lamp_piv; lo.location = (0, 0, -0.40)

    if animate_lamp:
        for fr in range(1, 182, 10):
            ang = ((fr - 1) / 180.0) * math.tau
            lamp_piv.rotation_euler = (math.radians(5.5 * math.sin(ang * 2.0)), math.radians(4.2 * math.cos(ang * 3.0)), 0.0)
            lamp_piv.keyframe_insert(data_path="rotation_euler", frame=fr)

    # 7. Wall-Mounted 1998 Bio-Radar (`[!] TARGET LOST`) + Red Mechanical Ascent Lever!
    if with_radar_and_lever:
        lcp.add_box(col, f"{name}_ControlMountPlate", (0.025, 0.68, 0.44), loc=(hw - 0.03, -0.62, 1.44), mat=mat_skirt, parent=root, bevel=0.004)
        lcp.build_wall_bioradar_1998(col, f"{name}_WallBioRadar", parent=root,
                                     loc=(hw - 0.10, -0.46, 1.48), rot=(0.0, 0.0, math.radians(-105.0)))
        lcp.add_box(col, f"{name}_LeverBox", (0.10, 0.16, 0.24), loc=(hw - 0.09, -0.82, 1.42), mat=mat_frame, parent=root, bevel=0.006)
        lcp.add_box(col, f"{name}_LeverSlot", (0.03, 0.04, 0.16), loc=(hw - 0.135, -0.82, 1.42), mat=lcp.make_pbr_mat(f"{name}_Slot_Mat", "#0A0C10", roughness=0.8), parent=root)
        lev_piv = bpy.data.objects.new(f"{name}_AscentLever", None)
        col.objects.link(lev_piv); lev_piv.parent = root
        lev_piv.location = (hw - 0.12, -0.82, 1.42)
        lev_piv.rotation_euler = (0.0, math.radians(-28.0), 0.0)
        lcp.add_cyl(col, f"{name}_LeverArm", 0.012, 0.24, 12, loc=(-0.10, 0.0, 0.08), rot=(0, math.radians(52), 0), mat=mat_frame, parent=lev_piv)
        lcp.add_cyl(col, f"{name}_LeverGrip", 0.026, 0.11, 14, loc=(-0.20, 0.0, 0.16), rot=(math.radians(90), 0, 0), mat=mat_red, parent=lev_piv)

    # 8. Optional Guide-Rail Friction Sparks
    if with_sparks:
        mat_sp = lcp.make_pbr_mat(f"{name}_Spark_Mat", "#FFE498", roughness=0.1, emission_hex="#FF9E2C", emission_strength=30.0)
        rng = random.Random(303)
        for ci, (cx, cy) in enumerate([(-hw * 1.04, -hw * 1.04), (hw * 1.04, -hw * 1.04), (-hw * 1.04, hw * 1.04), (hw * 1.04, hw * 1.04)]):
            for k in range(10):
                sx = cx + rng.uniform(-0.12, 0.12)
                sy = cy + rng.uniform(-0.12, 0.12)
                sz = 0.14 - rng.uniform(0.02, 0.55)
                lcp.add_box(col, f"{name}_Spark_{ci}_{k}", (0.008, 0.008, rng.uniform(0.06, 0.16)),
                            loc=(sx, sy, sz), rot=(rng.uniform(-0.3, 0.3), rng.uniform(-0.3, 0.3), 0),
                            mat=mat_sp, parent=root)
            if ci < 2:
                sld = bpy.data.lights.new(f"{name}_SparkLight_{ci}", type='POINT')
                sld.energy = 28.0; sld.color = (1.0, 0.58, 0.18); sld.shadow_soft_size = 0.08
                slo = bpy.data.objects.new(f"{name}_SparkLight_{ci}", sld)
                col.objects.link(slo); slo.parent = root; slo.location = (cx * 0.98, cy * 0.98, 0.12)

    return root


# ---------------------------------------------------------------------------
# SCENE A: master_crimson_cavern_v1.blend
# ---------------------------------------------------------------------------
def build_scene_a_crimson_cavern(skip_render=False):
    scene = lcp._init_clean_studio("#090305")
    nt_w = scene.world.node_tree
    bg = next(n for n in nt_w.nodes if n.type == 'BACKGROUND')
    bg.inputs["Color"].default_value = lcp.hex_rgba("#120508")
    bg.inputs["Strength"].default_value = 0.45

    col_geo = bpy.data.collections.new("01_Crimson_Cavern_Geo")
    col_story = bpy.data.collections.new("02_S01_3Hearts_And_LaoZhao_Props")
    col_cage = bpy.data.collections.new("03_S02_Elevator_Landing")
    col_lit = bpy.data.collections.new("04_Lighting_And_Cameras")
    for c in (col_geo, col_story, col_cage, col_lit):
        scene.collection.children.link(c)

    mat_wall = make_crimson_fleshrock_mat("EP03_CavernWall_FleshRock_Mat", scale=0.22, wet=True, vein_glow=0.32)
    mat_rib = make_crimson_fleshrock_mat("EP03_CavernRib_Flesh_Mat", scale=0.30, wet=True, vein_glow=0.45)
    mat_floor = make_wet_bloodmud_mat("EP03_CavernFloor_BloodMud_Mat")
    mat_steel = make_industrial_steel_mat("EP03_PortalSteel_Mat", "#4A525C", metallic=0.82, rough_bias=0.42)

    # 1. Organic Sculpted Wet Obsidian-Crimson Tunnel (Y = -15.5..+5m) expanding into Vaulted Chamber (Y = +5..+21m)
    bm = bmesh.new()
    ny, nu = 76, 48
    rings = []
    for iy in range(ny + 1):
        ty = iy / ny
        y = -15.5 + ty * 36.5
        expand = 1.0 / (1.0 + math.exp(-(y - 4.6) * 0.62))
        end_close = max(0.08, 1.0 - max(0.0, (y - 17.5) / 3.6) ** 2.0)
        rx_base = (2.25 + 4.45 * expand) * end_close
        rz_base = (2.25 + 3.45 * expand) * end_close
        z_center = 1.80 + 2.25 * expand
        x_center = 0.48 * math.sin(y * 0.24) * (1.0 - expand * 0.72)

        ring = []
        for iu in range(nu):
            ang = (iu / nu) * math.tau
            ca, sa = math.cos(ang), math.sin(ang)
            rib = 0.16 * math.sin(y * 2.05 + sa * 1.3) + 0.12 * math.cos(ang * 5.0 + y * 0.8)
            crag = 0.10 * math.sin(ang * 9.0 - y * 1.5) * math.cos(y * 0.9)
            r_mod = 1.0 + (rib + crag) * (0.12 if sa < -0.55 else 0.22)

            x = x_center + ca * rx_base * r_mod
            z = z_center + sa * rz_base * r_mod
            if z < 0.02:
                z = -0.06 + 0.05 * math.sin(x * 1.4 + y * 0.9)
            if x > 3.0 and 7.8 < y < 12.6 and 0.0 < z < 4.2:
                x = max(x, 6.2)
            ring.append(bm.verts.new((x, y, z)))
        rings.append(ring)

    for iy in range(ny):
        for iu in range(nu):
            iu2 = (iu + 1) % nu
            bm.faces.new((rings[iy][iu], rings[iy + 1][iu], rings[iy + 1][iu2], rings[iy][iu2])).smooth = True
    # Close far rear dome cap cleanly (zero dark pinhole at Y = +21m!)
    cap_v = bm.verts.new((0.0, 21.15, 3.85))
    last_ring = rings[-1]
    for iu in range(nu):
        iu2 = (iu + 1) % nu
        bm.faces.new((last_ring[iu], cap_v, last_ring[iu2])).smooth = True
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        f.normal_flip()
    me_cav = bpy.data.meshes.new("Crimson_Cavern_Shell_Mesh")
    bm.to_mesh(me_cav); bm.free()
    me_cav.materials.append(mat_wall)
    cav = bpy.data.objects.new("Crimson_Cavern_Shell", me_cav)
    col_geo.objects.link(cav)

    # 2. Wet Blood-Mud Floor Plane (exact Z = 0.0 walking surface, real 2K brown_mud_rocks_01 PBR!)
    bm_f = bmesh.new()
    bmesh.ops.create_grid(bm_f, x_segments=52, y_segments=76, size=1.0)
    for v in bm_f.verts:
        v.co.x *= 7.8
        v.co.y = v.co.y * 19.0 + 2.5
        edge = min(1.0, abs(v.co.x) / 5.5)
        v.co.z = 0.025 * math.sin(v.co.x * 2.1 + v.co.y * 1.5) * (0.30 + 0.70 * edge)
    bmesh.ops.recalc_face_normals(bm_f, faces=bm_f.faces)
    me_fl = bpy.data.meshes.new("Cavern_BloodMud_Floor_Mesh")
    bm_f.to_mesh(me_fl); bm_f.free()
    for p in me_fl.polygons:
        p.use_smooth = True
    me_fl.materials.append(mat_floor)
    fl = bpy.data.objects.new("Cavern_BloodMud_Floor", me_fl)
    col_geo.objects.link(fl)

    # 3. Organic Sculpted Hanging Rock-Flesh Stalactites (hugging upper walls, NEVER blocking center corridor!)
    rng = random.Random(516)
    for idx in range(24):
        sy = rng.uniform(-12.0, 16.5)
        expand = 1.0 / (1.0 + math.exp(-(sy - 4.6) * 0.62))
        side = -1.0 if (idx % 2 == 0) else 1.0
        # Keep away from center sightline in corridor!
        sx = side * rng.uniform(1.05 + 1.2 * expand, 1.85 + 3.4 * expand)
        sz_top = 3.55 + 3.45 * expand
        h_st = rng.uniform(0.55, 1.45 + 0.8 * expand)
        bm_s = bmesh.new()
        bmesh.ops.create_icosphere(bm_s, subdivisions=2, radius=1.0)
        for v in bm_s.verts:
            # Taper organically downward like a real wet limestone/flesh stalactite!
            t = (v.co.z + 1.0) * 0.5  # 0 at tip, 1 at ceiling root
            rad = (0.03 + 0.22 * (t ** 1.45)) * (0.85 + 0.30 * math.sin(v.co.z * 7.0 + idx))
            v.co.x = v.co.x * rad + 0.04 * math.sin(t * 5.0 + idx)
            v.co.y = v.co.y * rad + 0.04 * math.cos(t * 4.5 + idx)
            v.co.z = (t - 1.0) * h_st
        bmesh.ops.recalc_face_normals(bm_s, faces=bm_s.faces)
        me_s = bpy.data.meshes.new(f"Crimson_Stalactite_{idx:02d}_Mesh")
        bm_s.to_mesh(me_s); bm_s.free()
        for p in me_s.polygons:
            p.use_smooth = True
        me_s.materials.append(mat_rib)
        st = bpy.data.objects.new(f"Crimson_Stalactite_{idx:02d}", me_s)
        col_geo.objects.link(st)
        st.location = (sx, sy, sz_top + 0.15)

    # 4. S01 Environmental Storytelling: 2 Shattered Alcoves recessed deeper into fleshy rock wall + 22 dark obsidian-crimson shards
    h1 = lcp.build_crimson_heart_shattered(col_story, "S01_Alcove01_ShatteredHeart", loc=(-2.22, -7.8, 1.38))
    h1.rotation_euler = (0, 0, math.radians(-78))
    h2 = lcp.build_crimson_heart_shattered(col_story, "S01_Alcove02_ShatteredHeart", loc=( 2.26, -2.2, 1.46))
    h2.rotation_euler = (0, 0, math.radians(82))

    for i in range(22):
        py = -11.2 + i * 0.78 + rng.uniform(-0.25, 0.25)
        px = rng.uniform(-1.35, 1.35)
        sc = rng.uniform(0.55, 1.25)
        lcp.build_crimson_shard(col_story, f"S01_SprintShard_{i:02d}", seed=100 + i,
                                loc=(px, py, 0.022 * sc),
                                rot=(rng.uniform(-0.4, 0.4), rng.uniform(-0.4, 0.4), rng.uniform(0, 6)), scale=sc)

    # 5. 3rd Freshly Ruptured Crimson Heart (recessed into left chamber alcove wall) + Lao Zhao's Crime Scene directly below it!
    h3 = lcp.build_crimson_heart_shattered(col_story, "S01_Alcove03_FreshShatteredHeart", loc=(-2.48, 5.75, 1.30))
    h3.rotation_euler = (math.radians(-6), 0, math.radians(-42))
    for i in range(9):
        ang = rng.uniform(0, math.tau); r = rng.uniform(0.35, 1.40)
        lcp.build_crimson_shard(col_story, f"S01_Heart3_Shard_{i:02d}", seed=300 + i,
                                loc=(-1.95 + math.cos(ang) * r, 5.15 + math.sin(ang) * r, 0.022),
                                rot=(rng.uniform(-0.4, 0.4), rng.uniform(-0.4, 0.4), rng.uniform(0, 6)), scale=rng.uniform(0.60, 1.25))

    lcp.build_cracked_yellow_hardhat(col_story, "S01_LaoZhao_FallenHardHat",
                                     loc=(-1.15, 4.75, 0.14), rot=(math.radians(52), math.radians(-18), math.radians(24)), lamp_energy=240.0)
    lcp.build_sledgehammer(col_story, "S01_LaoZhao_Sledgehammer",
                           loc=(-1.92, 4.58, 0.06), rot=(math.radians(86), math.radians(8), math.radians(-38)))
    lcp.build_burnt_dynamite_stub(col_story, "S01_LaoZhao_BurntDynamite",
                                  loc=(-1.55, 5.12, 0.03), rot=(math.radians(88), 0, math.radians(42)))
    # Lay The Undertaker revolver flat on its side in the mud!
    lcp.build_undertaker_revolver(col_story, "S01_TheUndertaker_Revolver",
                                  loc=(-0.68, 5.15, 0.032), rot=(0.0, math.radians(90), math.radians(-32)))

    # 6. Right-Side Industrial Steel Elevator Landing (X = +4.55m, Y = +10.2m, gate OPEN welcoming refuge!)
    lcp.add_box(col_cage, "ShaftPortal_ConcreteLeft",  (1.20, 0.55, 3.60), loc=(3.85,  8.55, 1.75), mat=mat_steel, bevel=0.02)
    lcp.add_box(col_cage, "ShaftPortal_ConcreteRight", (1.20, 0.55, 3.60), loc=(3.85, 11.85, 1.75), mat=mat_steel, bevel=0.02)
    lcp.add_box(col_cage, "ShaftPortal_Lintel",        (1.25, 3.85, 0.65), loc=(3.85, 10.20, 3.35), mat=mat_steel, bevel=0.02)
    lcp.add_box(col_cage, "ShaftPortal_SteelApron",    (1.80, 3.40, 0.08), loc=(3.45, 10.20, -0.02), mat=mat_steel, bevel=0.01)
    build_industrial_elevator_cage(col_cage, "Cavern_SteelElevatorCage",
                                   origin=(4.55, 10.20, 0.0), rot_z=math.radians(-90.0),
                                   gate_open=0.85, with_sparks=False, with_radar_and_lever=True, animate_lamp=False)

    # 7. Dramatic Horror Lighting (Warm bloody abyss vs Cool white industrial cage refuge!)
    def add_pt(name, loc, energy, col_rgb, radius=0.55):
        ld = bpy.data.lights.new(name, type='POINT')
        ld.energy = energy; ld.color = col_rgb; ld.shadow_soft_size = radius
        lo = bpy.data.objects.new(name, ld)
        col_lit.objects.link(lo); lo.location = loc
        return lo

    add_pt("Lit_Corridor_Entry",      ( 0.0, -9.5, 2.7),  95.0, (0.95, 0.24, 0.14), 0.85)
    add_pt("Lit_Corridor_Mid",        ( 0.0, -3.5, 2.8), 115.0, (1.00, 0.22, 0.12), 0.90)
    add_pt("Lit_CrimeScene_Key",      (-0.6,  3.2, 2.4), 175.0, (0.86, 0.90, 1.00), 0.70)
    add_pt("Lit_Chamber_CrimsonDome", (-1.8, 13.8, 5.5), 580.0, (1.00, 0.16, 0.10), 1.65)
    add_pt("Lit_Chamber_DeepAbyss",   (-2.8, 16.5, 2.2), 300.0, (0.95, 0.12, 0.14), 1.25)
    add_pt("Lit_ElevatorRefuge_Spill",( 2.4, 10.2, 2.4), 320.0, (0.76, 0.92, 1.00), 0.85)

    # 8. 4 Preset Inspection Cameras
    cams = [
        lcp._add_cam(col_lit, "Cam_01_S01_SprintCorridor",         ( 0.10, -10.4, 1.55), (-0.15,  4.2, 1.15), lens=26.0),
        lcp._add_cam(col_lit, "Cam_02_S01_EmptyHeadlamp_3rdHeart", (-0.15,   2.5, 1.10), (-1.55,  5.2, 0.52), lens=36.0),
        lcp._add_cam(col_lit, "Cam_03_S02_MainChamber_CageEntrance",(-1.25,  4.4, 1.72), ( 2.20, 11.0, 1.68), lens=24.0),
        lcp._add_cam(col_lit, "Cam_04_Cavern_Overview",            (-3.20,  1.8, 3.60), ( 0.85, 10.5, 1.40), lens=22.0),
    ]
    scene.camera = cams[2]
    lcp._configure_ui(scene)
    try:
        bpy.ops.file.pack_all()
    except Exception:
        pass
    bpy.ops.wm.save_as_mainfile(filepath=OUT_CAVERN, compress=True)
    print(f"[SAVED SCENE A] {OUT_CAVERN}")

    if not skip_render:
        scene.render.resolution_x = 960; scene.render.resolution_y = 540
        if hasattr(scene.eevee, "taa_render_samples"):
            scene.eevee.taa_render_samples = 16
        for idx, c in enumerate(cams[:3]):
            scene.camera = c
            p = os.path.join(PREVIEW_DIR, f"envA_{idx + 1:02d}_{c.name}.png")
            scene.render.filepath = p
            bpy.ops.render.render(write_still=True)
            print(f"  Rendered Scene A preview: {p}")
        scene.camera = cams[2]
        scene.render.resolution_x = 1920; scene.render.resolution_y = 1080
        bpy.ops.wm.save_as_mainfile(filepath=OUT_CAVERN, compress=True)


# ---------------------------------------------------------------------------
# SCENE B: master_elevator_shaft_v1.blend
# ---------------------------------------------------------------------------
def build_scene_b_elevator_shaft(skip_render=False):
    scene = lcp._init_clean_studio("#070306")
    nt_w = scene.world.node_tree
    bg = next(n for n in nt_w.nodes if n.type == 'BACKGROUND')
    bg.inputs["Color"].default_value = lcp.hex_rgba("#0D060A")
    bg.inputs["Strength"].default_value = 0.35

    col_cage = bpy.data.collections.new("01_OriginLocked_ElevatorCage")
    col_shaft = bpy.data.collections.new("02_Looping_VerticalShaft")
    col_lit = bpy.data.collections.new("03_Lighting_And_Cameras")
    for c in (col_cage, col_shaft, col_lit):
        scene.collection.children.link(c)

    build_industrial_elevator_cage(col_cage, "Shaft_ElevatorCage_Origin",
                                   origin=(0.0, 0.0, 0.0), rot_z=0.0,
                                   gate_open=0.0, with_sparks=True, with_radar_and_lever=True, animate_lamp=True)

    mat_rail = make_industrial_steel_mat("EP03_GuideRail_Mat", "#4D5662", metallic=0.86, rough_bias=0.36)
    hw = 2.36 * 0.5
    for cx in (-hw * 1.07, hw * 1.07):
        for cy in (-hw * 1.07, hw * 1.07):
            lcp.add_box(col_shaft, f"Shaft_GuideRail_{cx:+.2f}_{cy:+.2f}", (0.09, 0.09, 28.0), loc=(cx, cy, 2.0), mat=mat_rail, bevel=0.006)

    mat_shaft, val_blend = make_shaft_biomeswitch_mat("EP03_ShaftWall_BiomeSwitch_Mat")

    loop_root = bpy.data.objects.new("Shaft_LoopScroll_Root", None)
    col_shaft.objects.link(loop_root)

    bm = bmesh.new()
    nz_seg, nu_seg = 48, 48
    TILE_H, RAD = 12.0, 3.65
    rings = []
    for iz in range(nz_seg + 1):
        tz = iz / nz_seg
        z = -6.0 + tz * TILE_H
        ph_z = tz * math.tau
        ring = []
        for iu in range(nu_seg):
            ang = (iu / nu_seg) * math.tau
            bump = 0.20 * math.sin(ang * 4.0 + ph_z * 2.0) + 0.13 * math.cos(ang * 7.0 - ph_z * 3.0) + 0.09 * math.sin(ph_z * 6.0)
            r = RAD + bump
            ring.append(bm.verts.new((math.cos(ang) * r, math.sin(ang) * r, z)))
        rings.append(ring)

    for iz in range(nz_seg):
        for iu in range(nu_seg):
            iu2 = (iu + 1) % nu_seg
            bm.faces.new((rings[iz][iu], rings[iz][iu2], rings[iz + 1][iu2], rings[iz + 1][iu])).smooth = True
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        f.normal_flip()
    me_tile = bpy.data.meshes.new("VerticalShaft_Tile12m_Mesh")
    bm.to_mesh(me_tile); bm.free()
    me_tile.materials.append(mat_shaft)

    for ti, z_off in enumerate((-TILE_H, 0.0, TILE_H)):
        tile_obj = bpy.data.objects.new(f"VerticalShaft_Tile_{ti}", me_tile)
        col_shaft.objects.link(tile_obj); tile_obj.parent = loop_root
        tile_obj.location = (0.0, 0.0, z_off)
        for rz in (-4.5, -1.5, 1.5, 4.5):
            bpy.ops.mesh.primitive_torus_add(major_radius=RAD - 0.18, minor_radius=0.11, major_segments=36, minor_segments=10,
                                             location=(0.0, 0.0, z_off + rz))
            sr = bpy.context.active_object; sr.name = f"Shaft_SupportRing_{ti}_{rz:+.1f}"
            sr.data.materials.append(mat_rail); lcp.link_exclusive(sr, col_shaft); sr.parent = loop_root

    scene.frame_start = 1; scene.frame_end = 180
    loop_root.location = (0.0, 0.0, 0.0); loop_root.keyframe_insert(data_path="location", frame=1)
    loop_root.location = (0.0, 0.0, -TILE_H); loop_root.keyframe_insert(data_path="location", frame=181)

    val_blend.outputs[0].default_value = 0.0; val_blend.outputs[0].keyframe_insert("default_value", frame=1)
    val_blend.outputs[0].default_value = 0.0; val_blend.outputs[0].keyframe_insert("default_value", frame=95)
    val_blend.outputs[0].default_value = 1.0; val_blend.outputs[0].keyframe_insert("default_value", frame=135)
    val_blend.outputs[0].default_value = 1.0; val_blend.outputs[0].keyframe_insert("default_value", frame=180)

    # Lighting transitions smoothly with `-38m` biome exit (Crimson Red f1..95 -> Cold Concrete Blue-Grey f135..180!)
    def add_pt(name, loc, energy, col_rgb, radius=0.6):
        ld = bpy.data.lights.new(name, type='POINT')
        ld.energy = energy; ld.color = col_rgb; ld.shadow_soft_size = radius
        lo = bpy.data.objects.new(name, ld)
        col_lit.objects.link(lo); lo.location = loc
        return lo, ld

    _, ld_abyss = add_pt("Lit_Shaft_CrimsonAbyss_Below", ( 0.0, -0.4, -3.8), 650.0, (1.0, 0.14, 0.10), 1.4)
    _, ld_rim_f = add_pt("Lit_Shaft_BiomeRim_Front",     ( 0.0, -2.5,  1.4), 280.0, (1.0, 0.18, 0.12), 0.9)
    _, ld_rim_b = add_pt("Lit_Shaft_BiomeRim_Back",      ( 0.0,  2.5,  1.6), 260.0, (0.95, 0.16, 0.12), 0.9)
    add_pt("Lit_Shaft_ColdTop_Skylight",                 ( 0.0,  0.0,  8.5), 460.0, (0.64, 0.82, 1.00), 1.8)

    for ld_b, e_red, e_cold in [(ld_abyss, 650.0, 90.0), (ld_rim_f, 280.0, 260.0), (ld_rim_b, 260.0, 240.0)]:
        ld_b.color = (1.0, 0.16, 0.11); ld_b.energy = e_red
        ld_b.keyframe_insert("color", frame=1); ld_b.keyframe_insert("energy", frame=1)
        ld_b.keyframe_insert("color", frame=95); ld_b.keyframe_insert("energy", frame=95)
        ld_b.color = (0.66, 0.78, 0.95); ld_b.energy = e_cold
        ld_b.keyframe_insert("color", frame=135); ld_b.keyframe_insert("energy", frame=135)
        ld_b.keyframe_insert("color", frame=180); ld_b.keyframe_insert("energy", frame=180)

    cams = [
        lcp._add_cam(col_lit, "Cam_01_CageInterior_POV",       (-0.45,  0.72, 1.56), ( 0.48, -1.65, 1.28), lens=22.0),
        lcp._add_cam(col_lit, "Cam_02_CageWall_RadarAndLever", (-0.15, -0.35, 1.52), ( 1.15, -0.62, 1.44), lens=38.0),
        lcp._add_cam(col_lit, "Cam_03_Shaft_VerticalTopDown",  (-1.85, -2.25, 5.45), ( 0.00,  0.00, 0.95), lens=24.0),
        lcp._add_cam(col_lit, "Cam_04_Shaft_ExteriorOverview", (-2.45, -2.35, 1.72), ( 0.15,  0.05, 1.25), lens=24.0),
    ]
    scene.camera = cams[0]
    scene.frame_set(24)
    lcp._configure_ui(scene)
    try:
        bpy.ops.file.pack_all()
    except Exception:
        pass
    bpy.ops.wm.save_as_mainfile(filepath=OUT_SHAFT, compress=True)
    print(f"[SAVED SCENE B] {OUT_SHAFT}")

    if not skip_render:
        scene.render.resolution_x = 960; scene.render.resolution_y = 540
        if hasattr(scene.eevee, "taa_render_samples"):
            scene.eevee.taa_render_samples = 16
        for idx, (c, fr) in enumerate([(cams[0], 24), (cams[1], 24), (cams[3], 24), (cams[3], 150)]):
            scene.frame_set(fr)
            scene.camera = c
            tag = f"{c.name}_Concrete" if fr == 150 else c.name
            p = os.path.join(PREVIEW_DIR, f"envB_{idx + 1:02d}_{tag}.png")
            scene.render.filepath = p
            bpy.ops.render.render(write_still=True)
            print(f"  Rendered Scene B preview: {p}")
        scene.frame_set(24)
        scene.camera = cams[0]
        scene.render.resolution_x = 1920; scene.render.resolution_y = 1080
        bpy.ops.wm.save_as_mainfile(filepath=OUT_SHAFT, compress=True)


# ---------------------------------------------------------------------------
# SCENE C: master_surface_headframe_v1.blend
# ---------------------------------------------------------------------------
def build_scene_c_surface_headframe(skip_render=False):
    scene = lcp._init_clean_studio("#090E16")
    nt_w = scene.world.node_tree
    bg = next(n for n in nt_w.nodes if n.type == 'BACKGROUND')
    bg.inputs["Color"].default_value = lcp.hex_rgba("#121D2D")
    bg.inputs["Strength"].default_value = 0.72

    col_ground = bpy.data.collections.new("01_WetConcrete_CrimsonInfection")
    col_head = bpy.data.collections.new("02_BlackSteel_Headframe_And_Cage")
    col_twist = bpy.data.collections.new("03_S05_3TissueSamples_Rain")
    col_lit = bpy.data.collections.new("04_NightRain_Lighting_Cameras")
    for c in (col_ground, col_head, col_twist, col_lit):
        scene.collection.children.link(c)

    mat_steel = make_industrial_steel_mat("EP03_HeadframeBlackSteel_Mat", "#38404B", metallic=0.86, rough_bias=0.36)
    mat_darkiron = make_industrial_steel_mat("EP03_SheaveIron_Mat", "#282F38", metallic=0.88, rough_bias=0.40)
    mat_concrete_inf, val_spread = make_surface_crimson_spread_mat("EP03_SurfaceConcrete_Infect_Mat", center=(0.18, -1.52, -0.055))
    mat_beacon_red = lcp.make_pbr_mat("EP03_BeaconRedGlass_Mat", "#FF1E14", roughness=0.12, emission_hex="#FF1C10", emission_strength=38.0)

    # 1. Rain-Slicked Concrete Collar Apron cleanly at Z = -0.055 (zero Z-fighting with cage floor deck at Z=0!)
    bm_g = bmesh.new()
    bmesh.ops.create_grid(bm_g, x_segments=64, y_segments=64, size=14.0)
    for v in bm_g.verts:
        v.co.z = -0.055 + 0.008 * math.sin(v.co.x * 1.4) * math.cos(v.co.y * 1.4)
    bmesh.ops.recalc_face_normals(bm_g, faces=bm_g.faces)
    me_g = bpy.data.meshes.new("Surface_ConcreteCollar_Mesh")
    bm_g.to_mesh(me_g); bm_g.free()
    for p in me_g.polygons:
        p.use_smooth = True
    me_g.materials.append(mat_concrete_inf)
    gr = bpy.data.objects.new("Surface_ConcreteCollar_Apron", me_g)
    col_ground.objects.link(gr)

    mat_curb = make_industrial_steel_mat("EP03_ConcreteCurb_Mat", "#4A5460", metallic=0.05, rough_bias=0.48)
    lcp.add_box(col_ground, "ShaftCollar_Curb_B", (3.20, 0.34, 0.16), loc=(0.0,  1.42, 0.04), mat=mat_curb, bevel=0.015)
    lcp.add_box(col_ground, "ShaftCollar_Curb_L", (0.34, 2.86, 0.16), loc=(-1.44, 0.12, 0.04), mat=mat_curb, bevel=0.015)
    lcp.add_box(col_ground, "ShaftCollar_Curb_R", (0.34, 2.86, 0.16), loc=( 1.44, 0.12, 0.04), mat=mat_curb, bevel=0.015)

    # 2. Emerged Origin-Locked Elevator Cage at 0m (Gate swung half-open!)
    build_industrial_elevator_cage(col_head, "Surface_EmergedElevatorCage",
                                   origin=(0.0, 0.0, 0.0), rot_z=0.0,
                                   gate_open=0.62, with_sparks=False, with_radar_and_lever=True, animate_lamp=True)

    # 3. Towering 11.2m Black Industrial Steel I-Beam Headframe Tower + Twin Sheave Wheels!
    def add_strut(sname, p1, p2, thick=0.14, mat=mat_steel):
        v1, v2 = Vector(p1), Vector(p2)
        mid = (v1 + v2) * 0.5
        d = v2 - v1
        q = Vector((0, 0, 1)).rotation_difference(d.normalized())
        obj = lcp.add_box(col_head, sname, (thick, thick, d.length), loc=mid, mat=mat, bevel=0.008)
        obj.rotation_mode = 'QUATERNION'; obj.rotation_quaternion = q
        return obj

    base_pts = [(-2.15, -2.15, -0.05), (2.15, -2.15, -0.05), (2.15, 2.15, -0.05), (-2.15, 2.15, -0.05)]
    top_pts  = [(-1.25, -1.25, 10.6),  (1.25, -1.25, 10.6),  (1.25, 1.25, 10.6),  (-1.25, 1.25, 10.6)]
    for i in range(4):
        add_strut(f"Headframe_MainLeg_{i}", base_pts[i], top_pts[i], thick=0.22)
        lcp.add_box(col_head, f"Headframe_Footing_{i}", (0.65, 0.65, 0.35), loc=(base_pts[i][0], base_pts[i][1], 0.12), mat=mat_curb, bevel=0.02)

    add_strut("Headframe_Backstay_L", (-1.25, 1.25, 10.2), (-2.2, 8.2, -0.05), thick=0.24)
    add_strut("Headframe_Backstay_R", ( 1.25, 1.25, 10.2), ( 2.2, 8.2, -0.05), thick=0.24)

    tiers = [3.6, 6.8, 10.2]
    for ti, zt in enumerate(tiers):
        f = zt / 10.6
        pts = [Vector(base_pts[i]).lerp(Vector(top_pts[i]), f) for i in range(4)]
        for i in range(4):
            add_strut(f"Headframe_Ring_{ti}_{i}", pts[i], pts[(i + 1) % 4], thick=0.14)
        if ti > 0:
            f_prev = tiers[ti - 1] / 10.6
            pts_p = [Vector(base_pts[i]).lerp(Vector(top_pts[i]), f_prev) for i in range(4)]
            for i in range(4):
                j = (i + 1) % 4
                add_strut(f"Headframe_XBraceA_{ti}_{i}", pts_p[i], pts[j], thick=0.075)
                add_strut(f"Headframe_XBraceB_{ti}_{i}", pts_p[j], pts[i], thick=0.075)

    lcp.add_box(col_head, "Headframe_CrownDeck", (2.90, 2.90, 0.14), loc=(0, 0, 10.55), mat=mat_steel, bevel=0.01)
    for wx in (-0.36, 0.36):
        bpy.ops.mesh.primitive_torus_add(major_radius=0.86, minor_radius=0.075, major_segments=32, minor_segments=12,
                                         location=(wx, 0.0, 11.45), rotation=(0, math.radians(90), 0))
        wh = bpy.context.active_object; wh.name = f"Headframe_SheaveWheel_{wx:+.2f}"
        wh.data.materials.append(mat_darkiron); lcp.link_exclusive(wh, col_head)
        for sp in range(8):
            lcp.add_cyl(col_head, f"Headframe_Spoke_{wx:+.2f}_{sp}", 0.028, 1.65, 8,
                        loc=(wx, 0.0, 11.45), rot=(sp * (math.pi / 4.0), 0, 0), mat=mat_darkiron)
        add_strut(f"Headframe_HoistCable_Vert_{wx:+.2f}", (wx, 0.0, 2.75), (wx, 0.0, 11.45), thick=0.026, mat=mat_darkiron)
        add_strut(f"Headframe_HoistCable_Winch_{wx:+.2f}", (wx, 0.0, 11.45), (wx * 2.2, 8.2, 1.8), thick=0.026, mat=mat_darkiron)

    lcp.add_box(col_head, "Surface_WinchHouse", (6.8, 4.4, 3.8), loc=(0.0, 10.2, 1.85), mat=mat_steel, bevel=0.04)
    for fx in (-6.5, -3.8, 3.8, 6.5):
        lcp.add_cyl(col_head, f"Surface_FencePost_{fx:+.1f}", 0.045, 2.3, 8, loc=(fx, 5.2, 1.10), mat=mat_steel)

    # 4. Prominent Front-Mounted Rotating Red Industrial Warning Beacon!
    beacon_piv = bpy.data.objects.new("Headframe_WarningBeacon_Pivot", None)
    col_head.objects.link(beacon_piv)
    beacon_piv.location = (-1.95, -2.18, 3.68)
    lcp.add_box(col_head, "Beacon_Bracket", (0.28, 0.34, 0.08), loc=(0.12, 0.16, -0.08), mat=mat_steel, parent=beacon_piv)
    lcp.add_cyl(col_head, "Beacon_Base", 0.12, 0.14, 16, loc=(0, 0, -0.04), mat=mat_steel, parent=beacon_piv)
    lcp.add_cyl(col_head, "Beacon_RedDome", 0.11, 0.25, 18, loc=(0, 0, 0.14), mat=mat_beacon_red, parent=beacon_piv)
    ld_b = bpy.data.lights.new("Beacon_SweepSpot", type='SPOT')
    ld_b.energy = 1800.0; ld_b.color = (1.0, 0.10, 0.08); ld_b.spot_size = math.radians(62.0); ld_b.spot_blend = 0.65
    lo_b = bpy.data.objects.new("Beacon_SweepSpot", ld_b)
    col_lit.objects.link(lo_b); lo_b.parent = beacon_piv; lo_b.location = (0, 0, 0.14)
    lo_b.rotation_euler = (math.radians(64.0), 0.0, math.radians(-135.0))
    ld_bp = bpy.data.lights.new("Beacon_GlowPoint", type='POINT')
    ld_bp.energy = 240.0; ld_bp.color = (1.0, 0.12, 0.08); ld_bp.shadow_soft_size = 0.28
    lo_bp = bpy.data.objects.new("Beacon_GlowPoint", ld_bp)
    col_lit.objects.link(lo_bp); lo_bp.parent = beacon_piv; lo_bp.location = (0, -0.08, 0.16)

    scene.frame_start = 1; scene.frame_end = 150
    for fr in (1, 91, 151):
        beacon_piv.rotation_euler = (0.0, 0.0, ((fr - 1) / 90.0) * math.tau)
        beacon_piv.keyframe_insert(data_path="rotation_euler", frame=fr)
    val_spread.outputs[0].default_value = 0.05; val_spread.outputs[0].keyframe_insert("default_value", frame=1)
    val_spread.outputs[0].default_value = 0.78; val_spread.outputs[0].keyframe_insert("default_value", frame=110)
    val_spread.outputs[0].default_value = 1.00; val_spread.outputs[0].keyframe_insert("default_value", frame=150)

    # 5. Final Twist Hero Props: 3 Twitching Tissue Samples + Seamless Radial-Faded Wet Dark-Ichor Contact Pools!
    mat_ooze = bpy.data.materials.new("EP03_SampleIchorPool_Mat")
    nt_o = mat_ooze.node_tree
    bsdf_o = lcp.get_bsdf(nt_o)
    bsdf_o.inputs["Base Color"].default_value = lcp.hex_rgba("#120103")
    bsdf_o.inputs["Roughness"].default_value = 0.04
    bsdf_o.inputs["Specular IOR Level"].default_value = 0.72
    if "Coat Weight" in bsdf_o.inputs:
        bsdf_o.inputs["Coat Weight"].default_value = 1.0
        bsdf_o.inputs["Coat Roughness"].default_value = 0.03
    tc_o = nt_o.nodes.new("ShaderNodeTexCoord")
    len_o = nt_o.nodes.new("ShaderNodeVectorMath"); len_o.operation = 'LENGTH'
    nt_o.links.new(tc_o.outputs["Object"], len_o.inputs[0])
    nz_o = nt_o.nodes.new("ShaderNodeTexNoise")
    nz_o.inputs["Scale"].default_value = 9.0; nz_o.inputs["Detail"].default_value = 6.0; nz_o.inputs["Distortion"].default_value = 1.6
    nt_o.links.new(tc_o.outputs["Object"], nz_o.inputs["Vector"])
    m_nz = nt_o.nodes.new("ShaderNodeMath"); m_nz.operation = 'MULTIPLY_ADD'; m_nz.inputs[1].default_value = 0.065; m_nz.inputs[2].default_value = -0.032
    nt_o.links.new(nz_o.outputs["Fac"], m_nz.inputs[0])
    add_r = nt_o.nodes.new("ShaderNodeMath"); add_r.operation = 'ADD'
    nt_o.links.new(len_o.outputs["Value"], add_r.inputs[0]); nt_o.links.new(m_nz.outputs["Value"], add_r.inputs[1])
    cr_a = nt_o.nodes.new("ShaderNodeValToRGB")
    cr_a.color_ramp.elements[0].position = 0.11; cr_a.color_ramp.elements[0].color = (0.88, 0.88, 0.88, 1.0)
    cr_a.color_ramp.elements[1].position = 0.24; cr_a.color_ramp.elements[1].color = (0.0, 0.0, 0.0, 1.0)
    nt_o.links.new(add_r.outputs["Value"], cr_a.inputs["Fac"])
    nt_o.links.new(cr_a.outputs["Color"], bsdf_o.inputs["Alpha"])
    if hasattr(mat_ooze, "surface_render_method"):
        mat_ooze.surface_render_method = 'BLENDED'

    sample_locs = [(0.16, -1.48, 0.002), (-0.16, -1.62, 0.002), (0.45, -1.66, 0.002)]
    for si, sl in enumerate(sample_locs):
        sc_b = 1.12 - si * 0.07
        ts = lcp.build_tissue_sample(col_twist, f"S05_TissueSample_{si + 1:02d}", seed=70 + si * 7, loc=sl, scale=sc_b)
        for fr in range(1, 152, 8):
            p = 1.0 + 0.07 * math.sin(fr * 0.42 + si * 1.9)
            ts.scale = (sc_b * p, sc_b * p, sc_b * (2.0 - p))
            ts.keyframe_insert(data_path="scale", frame=fr)
        # Smooth radial-alpha faded wet ichor puddle mesh (zero hard polygon edge!)
        bpy.ops.mesh.primitive_circle_add(vertices=48, radius=0.26 * sc_b, fill_type='TRIFAN', location=(sl[0], sl[1], 0.003))
        po = bpy.context.active_object
        po.name = f"S05_IchorPool_{si + 1:02d}"
        po.data.materials.append(mat_ooze)
        lcp.link_exclusive(po, col_twist)

    ld_ts = bpy.data.lights.new("Lit_Samples_CrimsonPulse", type='POINT')
    ld_ts.energy = 14.0; ld_ts.color = (0.95, 0.12, 0.07); ld_ts.shadow_soft_size = 0.28
    lo_ts = bpy.data.objects.new("Lit_Samples_CrimsonPulse", ld_ts)
    col_lit.objects.link(lo_ts); lo_ts.location = (0.16, -1.55, 0.32)

    # 6. Fine Cinema Night-Rain Streaks (delicate wind-angled mist threads, zero thick white sticks!)
    mat_rain = lcp.make_pbr_mat("EP03_RainStreak_Mat", "#9CBEE0", roughness=0.05, emission_hex="#6D96C4", emission_strength=0.45)
    rng = random.Random(909)
    for ri in range(80):
        rx = rng.uniform(-4.8, 4.8); ry = rng.uniform(-5.5, 3.8); rz = rng.uniform(0.5, 9.0)
        lcp.add_box(col_twist, f"RainDropStreak_{ri:02d}", (0.0022, 0.0022, rng.uniform(0.28, 0.62)),
                    loc=(rx, ry, rz), rot=(math.radians(9), math.radians(-5), 0), mat=mat_rain)

    # 7. Stormy Night-Rain Moonlight + Industrial Downlight under Headframe Crown
    lcp._add_area(col_lit, "Lit_NightRain_MoonKey",   (-6.5, -7.5, 9.5), (48, 0, -40), 1850.0, 8.0, (0.58, 0.74, 1.0))
    lcp._add_area(col_lit, "Lit_NightRain_BackRim",   ( 4.5,  6.5, 8.0), (54, 0, 145), 1200.0, 6.5, (0.66, 0.80, 1.0))
    lcp._add_area(col_lit, "Lit_Headframe_WorkFlood", ( 0.0, -2.0, 6.2), (16, 0,   0),  420.0, 2.2, (0.72, 0.86, 1.0))

    cams = [
        lcp._add_cam(col_lit, "Cam_01_S05_Headframe_NightRain",          (-4.60, -7.80, 1.72), ( 0.05,  0.00, 3.65), lens=24.0),
        lcp._add_cam(col_lit, "Cam_02_S05_Samples_CrimsonSpread_Macro",  ( 0.56, -2.85, 0.58), ( 0.16, -1.55, 0.00), lens=44.0),
        lcp._add_cam(col_lit, "Cam_03_S05_CageInterior_Exhausted",       (-0.45,  0.65, 1.05), ( 0.16, -1.65, 0.25), lens=26.0),
        lcp._add_cam(col_lit, "Cam_04_Surface_Overview",                 ( 6.80, -8.80, 6.20), ( 0.00,  0.50, 3.20), lens=26.0),
    ]
    scene.camera = cams[0]
    scene.frame_set(110)
    lcp._configure_ui(scene)
    try:
        bpy.ops.file.pack_all()
    except Exception:
        pass
    bpy.ops.wm.save_as_mainfile(filepath=OUT_SURFACE, compress=True)
    print(f"[SAVED SCENE C] {OUT_SURFACE}")

    if not skip_render:
        scene.render.resolution_x = 960; scene.render.resolution_y = 540
        if hasattr(scene.eevee, "taa_render_samples"):
            scene.eevee.taa_render_samples = 16
        for idx, c in enumerate(cams[:3]):
            scene.camera = c
            p = os.path.join(PREVIEW_DIR, f"envC_{idx + 1:02d}_{c.name}.png")
            scene.render.filepath = p
            bpy.ops.render.render(write_still=True)
            print(f"  Rendered Scene C preview: {p}")
        scene.camera = cams[0]
        scene.render.resolution_x = 1920; scene.render.resolution_y = 1080
        bpy.ops.wm.save_as_mainfile(filepath=OUT_SURFACE, compress=True)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    skip_render = ("--no-render" in argv)
    os.makedirs(PREVIEW_DIR, exist_ok=True)
    lcp.ensure_ui_textures()

    build_scene_a_crimson_cavern(skip_render=skip_render)
    build_scene_b_elevator_shaft(skip_render=skip_render)
    build_scene_c_surface_headframe(skip_render=skip_render)
    print("\nALL 3 EP03 MASTER ENVIRONMENTS (V2 PHOTOREAL) BUILT SUCCESSFULLY!")


if __name__ == "__main__":
    main()
