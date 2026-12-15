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
    scene = lcp._init_clean_studio("#040102")
    nt_w = scene.world.node_tree
    bg = next(n for n in nt_w.nodes if n.type == 'BACKGROUND')
    bg.inputs["Color"].default_value = lcp.hex_rgba("#060203")
    bg.inputs["Strength"].default_value = 0.08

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

    # 1. Open-Ended Abyssal T-Shaped Wet Obsidian-Crimson Cavern:
    #    - Bottom Stem Corridor extends endlessly back into pitch darkness (Y = +3.2 -> -35m)
    #    - Left Wing extends endlessly left into pitch darkness (X = 0 -> -33m), with Industrial Elevator Bay carved off its North wall!
    #    - Right Wing opens into a wider/taller vaulted Boss Crime Scene Chamber (X ≈ 4.5..12.0, H ≈ 8.2m),
    #      then narrows back into a dark tunnel extending endlessly right into pitch darkness (X = +12 -> +33m)!
    def sd_seg(px, py, ax, ay, bx, by):
        pax, pay = px - ax, py - ay
        bax, bay = bx - ax, by - ay
        h = max(0.0, min(1.0, (pax * bax + pay * bay) / (bax * bax + bay * bay)))
        return math.hypot(pax - bax * h, pay - bay * h)

    def smin(a, b, k):
        h = max(k - abs(a - b), 0.0) / k
        return min(a, b) - h * h * k * 0.25

    def eval_t_cavern(x, y):
        # Subtle organic cave weave on bottom stem and far left/right dark tunnels
        weave_stem = 0.20 * math.sin(y * 0.24) * max(0.0, min(1.0, (1.0 - y) / 4.0))
        weave_far_r = 0.55 * math.sin((x - 12.0) * 0.16) * max(0.0, min(1.0, (x - 12.0) / 5.0))
        weave_far_l = 0.50 * math.sin((-x - 10.0) * 0.15) * max(0.0, min(1.0, (-x - 10.0) / 5.0))

        # 3 endless tunnel arms forming an open-ended T
        d_stem = sd_seg(x - weave_stem, y, 0.0, -35.0, 0.0, 3.2) - 2.12
        d_cross = sd_seg(x, y - weave_far_r - weave_far_l, -33.0, 3.2, 33.0, 3.2) - 2.16
        # Left Wing North-Wall Elevator Station Bay ("副井马头门") at X = -7.6, Y = 3.2..7.6 (left drift continues past into darkness!)
        d_elev_bay = sd_seg(x, y, -7.6, 3.2, -7.6, 7.6) - 2.22
        # Wider & higher-vaulted Right Boss Crime Scene Chamber around (8.0, 3.4)
        dx_c = (x - 8.0) / 4.05
        dy_c = (y - 3.4) / 3.70
        d_dome = (math.hypot(dx_c, dy_c) - 1.0) * 3.85

        d_arms = smin(d_stem, d_cross, 0.80)
        d_arms = smin(d_arms, d_elev_bay, 0.55)
        d_t = smin(d_arms, d_dome, 1.15)

        # Localized vaulted ceiling over the Boss Chamber (rises smoothly to ~8.2m at X=8, drops back to ~3.8m in far right dark tunnel!)
        dome_w = math.exp(-((x - 8.0) / 4.2) ** 2) * math.exp(-((y - 3.4) / 4.6) ** 2)
        elev_w = math.exp(-((x + 7.6) / 3.0) ** 2) * max(0.0, min(1.0, (y - 2.0) / 2.2))
        h_ceil = 3.70 + 4.55 * dome_w + 0.55 * elev_w
        r_eff = 2.15 + 1.65 * dome_w + 0.10 * elev_w
        return d_t, h_ceil, r_eff

    def eval_t_z(x, y):
        d_t, h_ceil, r_eff = eval_t_cavern(x, y)
        if d_t < 0.0:
            u_in = min(1.0, max(0.0, -d_t / r_eff))
            arch = math.sqrt(max(0.0, 1.0 - (1.0 - u_in) ** 2.15))
            rib = 0.14 * math.sin(x * 1.85 + y * 1.65) + 0.10 * math.cos(x * 3.6 - y * 3.1)
            crag = 0.08 * math.sin(x * 7.0 + y * 6.2) * math.cos(x * 2.4 - y * 2.2)
            # Keep elevator shaft bay walls clean around steel portal & cage
            cage_damp = 0.22 if (abs(x + 7.6) < 2.2 and y > 4.4) else 1.0
            z = h_ceil * arch + (rib + crag) * (0.22 + 0.78 * arch) * cage_damp
        else:
            z = -0.26 - 0.16 * min(d_t, 1.5)
        return d_t, z

    # Non-uniform grid: crisp ~0.20m detail across hero T-junction + chamber + elevator bay,
    # stretching smoothly into 33-35m pitch-black tunnel extensions on Left, Right & Bottom!
    def make_axis_samples(segs):
        vals = []
        for idx_s, (a, b, n) in enumerate(segs):
            start_i = 0 if idx_s == 0 else 1
            for i in range(start_i, n + 1):
                vals.append(a + (b - a) * (i / n))
        return vals

    xs = make_axis_samples([(-36.0, -13.0, 28), (-13.0, 15.0, 140), (15.0, 36.0, 28)])
    ys = make_axis_samples([(-38.0, -14.0, 28), (-14.0, 10.4, 122)])
    nx, ny = len(xs) - 1, len(ys) - 1

    bm = bmesh.new()
    grid_v = [[None] * (nx + 1) for _ in range(ny + 1)]
    grid_d = [[10.0] * (nx + 1) for _ in range(ny + 1)]
    for iy, y in enumerate(ys):
        for ix, x in enumerate(xs):
            d_t, z = eval_t_z(x, y)
            grid_d[iy][ix] = d_t
            if d_t < 1.10:
                grid_v[iy][ix] = bm.verts.new((x, y, z))

    for iy in range(ny):
        for ix in range(nx):
            d00, d10 = grid_d[iy][ix], grid_d[iy][ix + 1]
            d11, d01 = grid_d[iy + 1][ix + 1], grid_d[iy + 1][ix]
            if min(d00, d10, d11, d01) < 0.55:
                v00 = grid_v[iy][ix]
                v10 = grid_v[iy][ix + 1]
                v11 = grid_v[iy + 1][ix + 1]
                v01 = grid_v[iy + 1][ix]
                if v00 and v10 and v11 and v01:
                    # Winding (v00, v01, v11, v10) produces exact -Z inward-facing normals!
                    bm.faces.new((v00, v01, v11, v10)).smooth = True

    me_cav = bpy.data.meshes.new("Crimson_Cavern_Shell_Mesh")
    bm.to_mesh(me_cav); bm.free()
    me_cav.materials.append(mat_wall)
    cav = bpy.data.objects.new("Crimson_Cavern_Shell", me_cav)
    col_geo.objects.link(cav)

    # 2. Wet Blood-Mud Floor Plane spanning all 3 endless dark tunnel arms (X: -37..+37m, Y: -39..+11m)
    bm_f = bmesh.new()
    bmesh.ops.create_grid(bm_f, x_segments=96, y_segments=80, size=1.0)
    for v in bm_f.verts:
        v.co.x = v.co.x * 37.0
        v.co.y = v.co.y * 25.0 - 14.0
        elev_flat = 0.0 if (abs(v.co.x + 7.6) < 2.4 and v.co.y > 4.0) else 1.0
        v.co.z = 0.022 * math.sin(v.co.x * 2.1 + v.co.y * 1.5) * elev_flat
    bmesh.ops.recalc_face_normals(bm_f, faces=bm_f.faces)
    me_fl = bpy.data.meshes.new("Cavern_BloodMud_Floor_Mesh")
    bm_f.to_mesh(me_fl); bm_f.free()
    for p in me_fl.polygons:
        p.use_smooth = True
    me_fl.materials.append(mat_floor)
    fl = bpy.data.objects.new("Cavern_BloodMud_Floor", me_fl)
    col_geo.objects.link(fl)

    # 3. Organic Sculpted Hanging Rock-Flesh Stalactites rooted cleanly along outer edges (clear Boss silhouette!)
    rng = random.Random(516)
    stalactite_coords = [
        # Stem corridor left & right upper ribs
        (-1.35, -10.2), (1.32, -8.8), (-1.42, -6.0), (1.38, -4.4), (-1.30, -1.6), (1.35, 0.2),
        # T-junction north wall overhang
        (-1.25, 4.45), (0.35, 4.55), (1.85, 4.45),
        # Left elevator wing upper edges & extending into darkness
        (-3.2, 1.95), (-4.4, 4.45), (-11.2, 2.05), (-12.5, 4.35),
        # Right high-vaulted Boss chamber outer rim ONLY (keep center vault open for crisp Boss + 20 Eyes silhouette!)
        (4.8, 1.25), (5.2, 5.25), (6.6, 0.55), (7.0, 6.15), (9.8, 0.85), (10.2, 5.95),
        # Far-right dark tunnel throat framing the abyssal continuation!
        (13.2, 2.05), (14.4, 4.35),
    ]
    for idx, (sx, sy) in enumerate(stalactite_coords):
        d_t, sz_top = eval_t_z(sx, sy)
        if d_t >= -0.25 or sz_top < 2.6:
            continue
        is_dome = (4.5 < sx < 11.5)
        h_st = rng.uniform(0.50, 0.92) if not is_dome else rng.uniform(0.85, 1.65)
        bm_s = bmesh.new()
        bmesh.ops.create_icosphere(bm_s, subdivisions=2, radius=1.0)
        for v in bm_s.verts:
            t = (v.co.z + 1.0) * 0.5  # 0 at tip, 1 at ceiling root
            rad = (0.03 + 0.20 * (t ** 1.45)) * (0.85 + 0.30 * math.sin(v.co.z * 7.0 + idx))
            v.co.x = v.co.x * rad + 0.035 * math.sin(t * 5.0 + idx)
            v.co.y = v.co.y * rad + 0.035 * math.cos(t * 4.5 + idx)
            v.co.z = (t - 1.0) * h_st
        bmesh.ops.recalc_face_normals(bm_s, faces=bm_s.faces)
        me_s = bpy.data.meshes.new(f"Crimson_Stalactite_{idx:02d}_Mesh")
        bm_s.to_mesh(me_s); bm_s.free()
        for p in me_s.polygons:
            p.use_smooth = True
        me_s.materials.append(mat_rib)
        st = bpy.data.objects.new(f"Crimson_Stalactite_{idx:02d}", me_s)
        col_geo.objects.link(st)
        st.location = (sx, sy, sz_top + 0.22)

    # 4. S01 Environmental Storytelling along Stem -> Turning Right (+X):
    #    Alcove 1 (left stem wall, faces +X) & Alcove 2 (right stem wall, faces -X) + dark obsidian-crimson floor shards
    h1 = lcp.build_crimson_heart_shattered(col_story, "S01_Alcove01_ShatteredHeart", loc=(-1.98, -7.20, 1.38))
    h1.rotation_euler = (0, 0, math.radians(82))
    h2 = lcp.build_crimson_heart_shattered(col_story, "S01_Alcove02_ShatteredHeart", loc=( 1.98, -2.00, 1.42))
    h2.rotation_euler = (0, 0, math.radians(-82))

    for i in range(16):
        py = -10.5 + i * 0.82 + rng.uniform(-0.22, 0.22)
        px = rng.uniform(-1.18, 1.18)
        sc = rng.uniform(0.55, 1.20)
        lcp.build_crimson_shard(col_story, f"S01_SprintShard_{i:02d}", seed=100 + i,
                                loc=(px, py, 0.022 * sc),
                                rot=(rng.uniform(-0.4, 0.4), rng.uniform(-0.4, 0.4), rng.uniform(0, 6)), scale=sc)
    for i in range(8):
        px = 0.8 + i * 0.72 + rng.uniform(-0.20, 0.20)
        py = 3.2 + rng.uniform(-1.05, 1.05)
        sc = rng.uniform(0.60, 1.25)
        lcp.build_crimson_shard(col_story, f"S01_TurnShard_{i:02d}", seed=200 + i,
                                loc=(px, py, 0.022 * sc),
                                rot=(rng.uniform(-0.4, 0.4), rng.uniform(-0.4, 0.4), rng.uniform(0, 6)), scale=sc)

    # 5. Right Wing Boss Crime Scene Chamber:
    #    3rd Freshly Ruptured Crimson Heart embedded in North Chamber wall (leaving far-right tunnel open into pitch black!)
    h3 = lcp.build_crimson_heart_shattered(col_story, "S01_Alcove03_FreshShatteredHeart", loc=(8.65, 6.80, 1.52))
    h3.rotation_euler = (math.radians(-6), 0, math.radians(-26))
    for i in range(9):
        ang = rng.uniform(0, math.tau); r = rng.uniform(0.35, 1.55)
        lcp.build_crimson_shard(col_story, f"S01_Heart3_Shard_{i:02d}", seed=300 + i,
                                loc=(8.45 + math.cos(ang) * r, 3.85 + math.sin(ang) * r, 0.022),
                                rot=(rng.uniform(-0.4, 0.4), rng.uniform(-0.4, 0.4), rng.uniform(0, 6)), scale=rng.uniform(0.62, 1.28))

    # Fallen cracked yellow hard hat on blood-mud floor, live beam sweeping across The Undertaker, burnt dynamite & sledgehammer!
    lcp.build_cracked_yellow_hardhat(col_story, "S01_LaoZhao_FallenHardHat",
                                     loc=(7.65, 3.25, 0.14), rot=(math.radians(52), math.radians(-18), math.radians(-58)), lamp_energy=260.0)
    lcp.build_sledgehammer(col_story, "S01_LaoZhao_Sledgehammer",
                           loc=(8.35, 2.75, 0.06), rot=(math.radians(86), math.radians(8), math.radians(-22)))
    lcp.build_burnt_dynamite_stub(col_story, "S01_LaoZhao_BurntDynamite",
                                  loc=(8.05, 3.82, 0.03), rot=(math.radians(88), 0, math.radians(34)))
    lcp.build_undertaker_revolver(col_story, "S01_TheUndertaker_Revolver",
                                  loc=(7.22, 3.72, 0.032), rot=(0.0, math.radians(90), math.radians(-42)))

    # 6. Left Wing North-Wall Industrial Steel Elevator Shaft Bay ("马头门" at X = -7.6m, Y = +6.35m, gate facing -Y into left drift!)
    #    Main left tunnel continues cleanly past X = -7.6m all the way to X = -33m into pitch-black darkness!
    lcp.add_box(col_cage, "ShaftPortal_ConcreteLeft",  (0.55, 1.20, 3.60), loc=(-9.25, 5.15, 1.75), mat=mat_steel, bevel=0.02)
    lcp.add_box(col_cage, "ShaftPortal_ConcreteRight", (0.55, 1.20, 3.60), loc=(-5.95, 5.15, 1.75), mat=mat_steel, bevel=0.02)
    lcp.add_box(col_cage, "ShaftPortal_Lintel",        (3.85, 1.25, 0.65), loc=(-7.60, 5.15, 3.35), mat=mat_steel, bevel=0.02)
    lcp.add_box(col_cage, "ShaftPortal_SteelApron",    (3.40, 1.80, 0.08), loc=(-7.60, 4.75, -0.02), mat=mat_steel, bevel=0.01)
    build_industrial_elevator_cage(col_cage, "Cavern_SteelElevatorCage",
                                   origin=(-7.60, 6.35, 0.0), rot_z=0.0,
                                   gate_open=0.85, with_sparks=False, with_radar_and_lever=True, animate_lamp=False)

    # 7. Dramatic Horror Lighting (Keep far Left/Right/Bottom extensions UNLIT so they vanish into true pitch-black!)
    def add_pt(name, loc, energy, col_rgb, radius=0.55):
        ld = bpy.data.lights.new(name, type='POINT')
        ld.energy = energy; ld.color = col_rgb; ld.shadow_soft_size = radius
        lo = bpy.data.objects.new(name, ld)
        col_lit.objects.link(lo); lo.location = loc
        return lo

    add_pt("Lit_Corridor_Entry",       ( 0.0, -9.5, 2.7),  95.0, (0.95, 0.24, 0.14), 0.85)
    add_pt("Lit_Corridor_Mid",         ( 0.0, -3.0, 2.7), 110.0, (1.00, 0.22, 0.12), 0.90)
    add_pt("Lit_TJunction_RightSpill", ( 1.4,  3.2, 2.8), 115.0, (1.00, 0.24, 0.12), 0.85)
    add_pt("Lit_CrimeScene_Key",       ( 6.5,  3.3, 2.6), 165.0, (0.86, 0.90, 1.00), 0.70)
    add_pt("Lit_Chamber_CrimsonDome",  ( 8.2,  3.8, 6.5), 520.0, (1.00, 0.16, 0.10), 1.65)
    add_pt("Lit_ElevatorRefuge_Spill", (-7.6,  3.6, 2.6), 340.0, (0.76, 0.92, 1.00), 0.85)

    # 8. 4 Preset Inspection Cameras (Stem, Right Boss Chamber + Dark Tunnel, Left Wing + Elevator Bay + Dark Tunnel, Looking Back Down Stem)
    cams = [
        lcp._add_cam(col_lit, "Cam_01_S01_StemSprint",             ( 0.10, -10.4, 1.55), ( 0.05,  4.2, 1.35), lens=26.0),
        lcp._add_cam(col_lit, "Cam_02_S01_RightCrimeScene",        ( 4.10,   2.4, 1.48), ( 9.20,  4.1, 0.95), lens=26.0),
        lcp._add_cam(col_lit, "Cam_03_S02_LeftElevatorWing",       ( 0.50,   2.8, 1.68), (-9.20,  3.8, 1.42), lens=24.0),
        lcp._add_cam(col_lit, "Cam_04_Stem_LookingBackDark",       ( 0.00,  -4.0, 1.65), ( 0.00,-24.0, 1.30), lens=24.0),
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


def make_clean_minerock_mat(name="EP03_UpperMineRock_Mat", scale=0.22, wet=True):
    """Photoreal clean damp grey-slate upper-level mine rock (real 2K rock_face_03 PBR, ZERO crimson veins!)."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree; nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Specular IOR Level"].default_value = 0.56 if wet else 0.40
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.24 if wet else 0.05
        bsdf.inputs["Coat Roughness"].default_value = 0.28

    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (scale, scale, scale)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])

    diff_img = _load_img("rock_face_03_Diffuse.jpg", "rock_face_03_Diffuse.jpg", "sRGB")
    rough_img = _load_img("rock_face_03_Rough.jpg", "rock_face_03_Rough.jpg", "Non-Color")
    nor_img = _load_img("rock_face_03_nor_gl.jpg", "rock_face_03_nor_gl.jpg", "Non-Color")

    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 2.0
    nz.inputs["Detail"].default_value = 6.0
    nz.inputs["Roughness"].default_value = 0.65
    nt.links.new(mp.outputs["Vector"], nz.inputs["Vector"])

    cr_col = nt.nodes.new("ShaderNodeValToRGB")
    cr_col.color_ramp.elements[0].position = 0.25
    cr_col.color_ramp.elements[0].color = lcp.hex_rgba("#1C222A")
    cr_col.color_ramp.elements[1].position = 0.78
    cr_col.color_ramp.elements[1].color = lcp.hex_rgba("#4A535E")
    nt.links.new(nz.outputs["Fac"], cr_col.inputs["Fac"])

    if diff_img:
        t_d = nt.nodes.new("ShaderNodeTexImage")
        t_d.image = diff_img; t_d.projection = 'BOX'; t_d.projection_blend = 0.35
        nt.links.new(mp.outputs["Vector"], t_d.inputs["Vector"])
        m_mul = nt.nodes.new("ShaderNodeMix")
        m_mul.data_type = 'RGBA'; m_mul.blend_type = 'MULTIPLY'; m_mul.inputs["Factor"].default_value = 0.88
        nt.links.new(cr_col.outputs["Color"], m_mul.inputs["A"])
        nt.links.new(t_d.outputs["Color"], m_mul.inputs["B"])
        nt.links.new(m_mul.outputs["Result"], bsdf.inputs["Base Color"])
    else:
        nt.links.new(cr_col.outputs["Color"], bsdf.inputs["Base Color"])

    r_map = nt.nodes.new("ShaderNodeMapRange")
    r_map.inputs["To Min"].default_value = 0.26 if wet else 0.62
    r_map.inputs["To Max"].default_value = 0.68 if wet else 0.90
    if rough_img:
        t_r = nt.nodes.new("ShaderNodeTexImage")
        t_r.image = rough_img; t_r.projection = 'BOX'; t_r.projection_blend = 0.35
        nt.links.new(mp.outputs["Vector"], t_r.inputs["Vector"])
        nt.links.new(t_r.outputs["Color"], r_map.inputs["Value"])
    else:
        nt.links.new(nz.outputs["Fac"], r_map.inputs["Value"])
    nt.links.new(r_map.outputs["Result"], bsdf.inputs["Roughness"])

    if nor_img:
        t_n = nt.nodes.new("ShaderNodeTexImage")
        t_n.image = nor_img; t_n.projection = 'BOX'; t_n.projection_blend = 0.35
        nt.links.new(mp.outputs["Vector"], t_n.inputs["Vector"])
        nmap = nt.nodes.new("ShaderNodeNormalMap"); nmap.inputs["Strength"].default_value = 1.10
        nt.links.new(t_n.outputs["Color"], nmap.inputs["Color"])
        nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


# ---------------------------------------------------------------------------
# SCENE C: master_surface_headframe_v1.blend (Upper-Level Mine Entrance Cavern)
# ---------------------------------------------------------------------------
def build_scene_c_surface_headframe(skip_render=False):
    scene = lcp._init_clean_studio("#070B12")
    nt_w = scene.world.node_tree
    bg = next(n for n in nt_w.nodes if n.type == 'BACKGROUND')
    bg.inputs["Color"].default_value = lcp.hex_rgba("#101B2C")
    bg.inputs["Strength"].default_value = 0.58

    col_ground = bpy.data.collections.new("01_WetConcrete_CrimsonInfection")
    col_head = bpy.data.collections.new("02_UpperMine_Cavern_And_Cage")
    col_twist = bpy.data.collections.new("03_S05_3TissueSamples_Rain")
    col_lit = bpy.data.collections.new("04_NightRain_Lighting_Cameras")
    for c in (col_ground, col_head, col_twist, col_lit):
        scene.collection.children.link(c)

    mat_rock = make_clean_minerock_mat("EP03_UpperMineRock_Mat", scale=0.22, wet=True)
    mat_rock_rib = make_clean_minerock_mat("EP03_UpperMineRib_Mat", scale=0.30, wet=True)
    mat_steel = make_industrial_steel_mat("EP03_HeadframeBlackSteel_Mat", "#3E4752", metallic=0.84, rough_bias=0.38)
    mat_darkiron = make_industrial_steel_mat("EP03_SheaveIron_Mat", "#282F38", metallic=0.88, rough_bias=0.40)
    mat_curb = make_industrial_steel_mat("EP03_ConcreteCurb_Mat", "#49525E", metallic=0.06, rough_bias=0.52)
    mat_haz = lcp.make_pbr_mat("EP03_UpperHazardYellow_Mat", "#C88E1A", roughness=0.48, bump_scale=36, bump_strength=0.14)
    mat_concrete_inf, val_spread = make_surface_crimson_spread_mat("EP03_SurfaceConcrete_Infect_Mat", center=(0.18, -1.52, -0.055))
    mat_beacon_red = lcp.make_pbr_mat("EP03_BeaconRedGlass_Mat", "#FF1E14", roughness=0.12, emission_hex="#FF1C10", emission_strength=38.0)
    mat_workbulb = lcp.make_pbr_mat("EP03_UpperWorkLamp_Mat", "#E8F4FF", roughness=0.10, emission_hex="#D8EEFF", emission_strength=24.0)

    # 1. Carved Upper-Level Clean Grey-Slate Mine Entrance Cavern (same SDF architecture as Shot 1 Scene A!)
    #    - North-Wall Elevator Shaft Bay ("上层副井马头门") around (0, 0) recessed cleanly into rock wall
    #    - Main Sheltered Vaulted Landing Chamber around (0, -4.4) with enclosed overhead rock ceiling (H ~ 5.0m)
    #    - Left Entrance Tunnel curving to X = -10.8, Y = -1.2 opening into the arched Mine Entrance Mouth (矿洞入口)
    #    - Right & South Upper Mine Drifts extending cleanly into deep darkness behind camera
    def sd_seg(px, py, ax, ay, bx, by):
        pax, pay = px - ax, py - ay
        bax, bay = bx - ax, by - ay
        h = max(0.0, min(1.0, (pax * bax + pay * bay) / (bax * bax + bay * bay)))
        return math.hypot(pax - bax * h, pay - bay * h)

    def smin(a, b, k):
        h = max(k - abs(a - b), 0.0) / k
        return min(a, b) - h * h * k * 0.25

    def eval_upper_cavern(x, y):
        # Elevator shaft alcove recessed into north rock wall (X=0, Y=-2.5..+2.0)
        d_elev = sd_seg(x, y, 0.0, -2.8, 0.0, 2.0) - 2.28
        # Main landing chamber in front of elevator bay (wide enough for camera + clear rock walls)
        dx_c = (x - 0.6) / 4.85
        dy_c = (y + 4.4) / 3.55
        d_chamber = (math.hypot(dx_c, dy_c) - 1.0) * 4.10
        # Left mine entrance tunnel opening out to the stormy night mine mouth at X = -10.8, Y = -1.2!
        d_mouth = sd_seg(x, y, -1.8, -3.6, -13.5, -1.0) - 2.65
        # Right upper drift continuing into pitch-black mine depth
        d_right = sd_seg(x, y, 3.2, -4.2, 22.0, -3.8) - 2.35
        # South camera backing alcove so S05b-1 camera at (+3.4, -6.5) sits deep inside enclosed mine rock!
        d_south = sd_seg(x, y, 2.2, -4.5, 4.2, -16.0) - 2.85

        d = smin(d_chamber, d_elev, 0.65)
        d = smin(d, d_mouth, 0.85)
        d = smin(d, d_right, 0.85)
        d = smin(d, d_south, 0.90)

        # Vaulted ceiling height: ~5.1m in main landing & shaft throat, ~4.0m at arched cave mouth, ~3.9m in right drift
        chamber_w = math.exp(-((x - 0.5) / 4.6) ** 2) * math.exp(-((y + 4.0) / 4.2) ** 2)
        elev_w = math.exp(-(x / 2.6) ** 2) * max(0.0, min(1.0, (y + 1.8) / 2.2))
        mouth_w = math.exp(-((x + 10.2) / 3.2) ** 2)
        h_ceil = 3.85 + 1.25 * chamber_w + 1.35 * elev_w + 0.35 * mouth_w
        r_eff = 2.45 + 1.45 * chamber_w + 0.15 * elev_w
        return d, h_ceil, r_eff

    def eval_upper_z(x, y):
        d, h_ceil, r_eff = eval_upper_cavern(x, y)
        if d < 0.0:
            u_in = min(1.0, max(0.0, -d / r_eff))
            arch = math.sqrt(max(0.0, 1.0 - (1.0 - u_in) ** 2.10))
            rib = 0.15 * math.sin(x * 1.75 + y * 1.55) + 0.11 * math.cos(x * 3.4 - y * 2.9)
            crag = 0.08 * math.sin(x * 6.5 + y * 5.8) * math.cos(x * 2.2 - y * 2.1)
            cage_damp = 0.18 if (abs(x) < 2.25 and y > -1.6) else 1.0
            z = h_ceil * arch + (rib + crag) * (0.24 + 0.76 * arch) * cage_damp
        else:
            z = -0.28 - 0.16 * min(d, 1.4)
        return d, z

    def make_axis_samples(segs):
        vals = []
        for idx_s, (a, b, n) in enumerate(segs):
            start_i = 0 if idx_s == 0 else 1
            for i in range(start_i, n + 1):
                vals.append(a + (b - a) * (i / n))
        return vals

    # Stop X cleanly at -10.8m so the left tunnel forms a crisp open arched Mine Entrance Mouth!
    xs = make_axis_samples([(-10.8, -5.0, 32), (-5.0, 6.5, 64), (6.5, 22.0, 24)])
    ys = make_axis_samples([(-16.0, -8.5, 20), (-8.5, 3.6, 68)])
    nx, ny = len(xs) - 1, len(ys) - 1

    bm_c = bmesh.new()
    grid_v = [[None] * (nx + 1) for _ in range(ny + 1)]
    grid_d = [[10.0] * (nx + 1) for _ in range(ny + 1)]
    for iy, y in enumerate(ys):
        for ix, x in enumerate(xs):
            d, z = eval_upper_z(x, y)
            grid_d[iy][ix] = d
            if d < 1.15:
                grid_v[iy][ix] = bm_c.verts.new((x, y, z))

    for iy in range(ny):
        for ix in range(nx):
            d00, d10 = grid_d[iy][ix], grid_d[iy][ix + 1]
            d11, d01 = grid_d[iy + 1][ix + 1], grid_d[iy + 1][ix]
            if min(d00, d10, d11, d01) < 0.55:
                v00 = grid_v[iy][ix]
                v10 = grid_v[iy][ix + 1]
                v11 = grid_v[iy + 1][ix + 1]
                v01 = grid_v[iy + 1][ix]
                if v00 and v10 and v11 and v01:
                    bm_c.faces.new((v00, v01, v11, v10)).smooth = True

    me_cav = bpy.data.meshes.new("UpperMine_Cavern_Shell_Mesh")
    bm_c.to_mesh(me_cav); bm_c.free()
    me_cav.materials.append(mat_rock)
    cav = bpy.data.objects.new("UpperMine_Cavern_Shell", me_cav)
    col_head.objects.link(cav)

    # Sculpted damp grey rock stalactites & overhanging ribs (matches Shot 1 rock language!)
    rng_st = random.Random(305)
    stal_coords = [
        (-2.8, -1.8), (2.7, -1.9), (-4.2, -4.2), (3.8, -2.8),
        (-5.6, -0.6), (-7.2, -3.4), (-8.6, 0.2), (-9.4, -2.8),
        (5.5, -2.5), (6.2, -5.2), (-1.2, -6.4), (1.8, -6.8),
    ]
    for idx, (sx, sy) in enumerate(stal_coords):
        d_s, sz_top = eval_upper_z(sx, sy)
        if d_s >= -0.25 or sz_top < 2.5:
            continue
        h_st = rng_st.uniform(0.45, 0.88)
        bm_s = bmesh.new()
        bmesh.ops.create_icosphere(bm_s, subdivisions=2, radius=1.0)
        for v in bm_s.verts:
            t = (v.co.z + 1.0) * 0.5
            rad = (0.035 + 0.19 * (t ** 1.4)) * (0.85 + 0.30 * math.sin(v.co.z * 6.5 + idx))
            v.co.x = v.co.x * rad + 0.03 * math.sin(t * 5.0 + idx)
            v.co.y = v.co.y * rad + 0.03 * math.cos(t * 4.5 + idx)
            v.co.z = (t - 1.0) * h_st
        bmesh.ops.recalc_face_normals(bm_s, faces=bm_s.faces)
        me_s = bpy.data.meshes.new(f"UpperMine_Stalactite_{idx:02d}_Mesh")
        bm_s.to_mesh(me_s); bm_s.free()
        for p in me_s.polygons:
            p.use_smooth = True
        me_s.materials.append(mat_rock_rib)
        st = bpy.data.objects.new(f"UpperMine_Stalactite_{idx:02d}", me_s)
        col_head.objects.link(st)
        st.location = (sx, sy, sz_top + 0.20)

    # Mine Entrance Mouth Concrete & Steel Portal Frame at X = -10.5, Y = -1.6 (angled slightly along tunnel axis!)
    mouth_root = bpy.data.objects.new("UpperMine_EntranceMouth_Portal", None)
    col_head.objects.link(mouth_root)
    mouth_root.location = (-10.5, -1.65, 0.0)
    mouth_root.rotation_euler = (0.0, 0.0, math.radians(-12.5))
    lcp.add_box(col_head, "MineMouth_ConcretePier_L", (1.25, 0.85, 4.40), loc=(0.0, -2.55, 2.15), mat=mat_curb, parent=mouth_root, bevel=0.04)
    lcp.add_box(col_head, "MineMouth_ConcretePier_R", (1.25, 0.85, 4.40), loc=(0.0,  2.55, 2.15), mat=mat_curb, parent=mouth_root, bevel=0.04)
    lcp.add_box(col_head, "MineMouth_ConcreteLintel", (1.40, 6.20, 1.15), loc=(0.0,  0.00, 4.25), mat=mat_curb, parent=mouth_root, bevel=0.05)
    lcp.add_box(col_head, "MineMouth_SteelArchBeam",  (0.32, 4.70, 0.24), loc=(0.42, 0.00, 3.62), mat=mat_steel, parent=mouth_root, bevel=0.01)
    # Weathered dark-iron mine-mouth entrance ribs tucked cleanly inside the left tunnel arch
    mat_ribiron = make_industrial_steel_mat("EP03_MineRibIron_Mat", "#20262E", metallic=0.72, rough_bias=0.66)
    for rx in (1.6, 3.2):
        lcp.add_box(col_head, f"MineMouth_RibPostL_{rx:.1f}", (0.18, 0.18, 3.35), loc=(rx, -2.05, 1.65), mat=mat_ribiron, parent=mouth_root, bevel=0.01)
        lcp.add_box(col_head, f"MineMouth_RibPostR_{rx:.1f}", (0.18, 0.18, 3.35), loc=(rx,  2.05, 1.65), mat=mat_ribiron, parent=mouth_root, bevel=0.01)
        lcp.add_box(col_head, f"MineMouth_RibTop_{rx:.1f}",   (0.18, 4.15, 0.18), loc=(rx,  0.00, 3.35), mat=mat_ribiron, parent=mouth_root, bevel=0.01)
    # Yellow/black entrance warning gate post & half-open steel barrier rail at mine mouth
    lcp.add_cyl(col_head, "MineMouth_BarrierPost_L", 0.065, 1.18, 12, loc=(0.2, -1.85, 0.56), mat=mat_haz, parent=mouth_root)
    lcp.add_cyl(col_head, "MineMouth_BarrierPost_R", 0.065, 1.18, 12, loc=(0.2,  1.85, 0.56), mat=mat_haz, parent=mouth_root)
    lcp.add_box(col_head, "MineMouth_BarrierArm",    (0.07, 2.25, 0.10), loc=(0.2, -0.70, 0.88), rot=(math.radians(22), 0, 0), mat=mat_haz, parent=mouth_root, bevel=0.01)
    # Dark outer hillside rock silhouettes just beyond the cave mouth so exterior feels mountainous, NOT flat ocean/void!
    for idx_b, (bx, by, bz, sx, sy, sz) in enumerate([
        (-13.8, -5.8, 2.2, 2.8, 3.2, 4.2),
        (-14.2,  3.2, 2.4, 3.0, 3.4, 4.6),
        (-19.5, -1.2, 1.8, 4.0, 8.5, 3.2),
    ]):
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=1.0, location=(bx, by, bz))
        bo = bpy.context.active_object
        bo.name = f"MineMouth_OuterCliff_{idx_b}"
        bo.scale = (sx, sy, sz)
        bpy.ops.object.transform_apply(scale=True)
        for p in bo.data.polygons:
            p.use_smooth = True
        bo.data.materials.append(mat_rock)
        lcp.link_exclusive(bo, col_head)

    # 2. Rain-Damp Upper Mine Floor & Concrete Collar Apron at Z = -0.055 (zero Z-fighting with cage deck at Z=0!)
    bm_g = bmesh.new()
    bmesh.ops.create_grid(bm_g, x_segments=88, y_segments=72, size=1.0)
    for v in bm_g.verts:
        v.co.x = v.co.x * 26.0 + 1.0
        v.co.y = v.co.y * 14.0 - 5.5
        flat_apron = 0.0 if (abs(v.co.x) < 2.8 and -3.2 < v.co.y < 1.8) else 1.0
        v.co.z = -0.055 + 0.020 * math.sin(v.co.x * 1.4 + v.co.y * 1.2) * flat_apron
    bmesh.ops.recalc_face_normals(bm_g, faces=bm_g.faces)
    me_g = bpy.data.meshes.new("Surface_ConcreteCollar_Mesh")
    bm_g.to_mesh(me_g); bm_g.free()
    for p in me_g.polygons:
        p.use_smooth = True
    me_g.materials.append(mat_concrete_inf)
    gr = bpy.data.objects.new("Surface_ConcreteCollar_Apron", me_g)
    col_ground.objects.link(gr)

    lcp.add_box(col_ground, "ShaftCollar_Curb_B", (3.20, 0.34, 0.16), loc=(0.0,  1.42, 0.04), mat=mat_curb, bevel=0.015)
    lcp.add_box(col_ground, "ShaftCollar_Curb_L", (0.34, 2.86, 0.16), loc=(-1.44, 0.12, 0.04), mat=mat_curb, bevel=0.015)
    lcp.add_box(col_ground, "ShaftCollar_Curb_R", (0.34, 2.86, 0.16), loc=( 1.44, 0.12, 0.04), mat=mat_curb, bevel=0.015)

    # 3. Upper-Level Industrial Steel Elevator Portal Bay ("上层副井马头门" — matches Shot 1's ShaftPortal!)
    lcp.add_box(col_head, "ShaftPortal_ConcreteLeft",  (0.60, 1.30, 3.75), loc=(-1.64, -1.08, 1.82), mat=mat_steel, bevel=0.02)
    lcp.add_box(col_head, "ShaftPortal_ConcreteRight", (0.60, 1.30, 3.75), loc=( 1.64, -1.08, 1.82), mat=mat_steel, bevel=0.02)
    lcp.add_box(col_head, "ShaftPortal_Lintel",        (3.92, 1.35, 0.68), loc=( 0.00, -1.08, 3.45), mat=mat_steel, bevel=0.02)
    # Recessed back & side concrete liner walls behind the elevator shaft pocket so ZERO void ever peeks through cage bars!
    lcp.add_box(col_head, "ShaftBay_BackWall",  (4.20, 0.45, 6.20), loc=( 0.00,  1.88, 2.90), mat=mat_curb, bevel=0.02)
    lcp.add_box(col_head, "ShaftBay_SideWallL", (0.45, 3.20, 6.20), loc=(-1.92,  0.40, 2.90), mat=mat_curb, bevel=0.02)
    lcp.add_box(col_head, "ShaftBay_SideWallR", (0.45, 3.20, 6.20), loc=( 1.92,  0.40, 2.90), mat=mat_curb, bevel=0.02)

    # Guide rails & twin hoist cables rising cleanly up into the dark recessed rock shaft throat!
    hw = 2.36 * 0.5
    for cx in (-hw * 1.07, hw * 1.07):
        for cy in (-hw * 1.07, hw * 1.07):
            lcp.add_box(col_head, f"UpperShaft_GuideRail_{cx:+.2f}_{cy:+.2f}", (0.09, 0.09, 6.4), loc=(cx, cy, 3.0), mat=mat_steel, bevel=0.006)
    for wx in (-0.32, 0.32):
        lcp.add_cyl(col_head, f"UpperShaft_HoistCable_{wx:+.2f}", 0.018, 3.8, 10, loc=(wx, 0.0, 4.55), mat=mat_darkiron)
    # Yellow safety bollards & wall electrical conduit flanking the shaft portal
    for bx in (-2.28, 2.28):
        lcp.add_cyl(col_head, f"UpperShaft_Bollard_{bx:+.1f}", 0.075, 0.92, 14, loc=(bx, -1.95, 0.41), mat=mat_haz)
    lcp.add_box(col_head, "UpperShaft_JunctionBox", (0.28, 0.42, 0.58), loc=(1.96, -1.68, 1.55), mat=mat_steel, bevel=0.015)

    # Overhead caged industrial floodlight fixture mounted under the portal rock arch
    lcp.add_box(col_head, "UpperPortal_FloodHousing", (0.68, 0.26, 0.16), loc=(0.0, -1.92, 3.55), rot=(math.radians(24), 0, 0), mat=mat_steel, bevel=0.01)
    lcp.add_box(col_head, "UpperPortal_FloodGlass",   (0.58, 0.20, 0.04), loc=(0.0, -1.95, 3.47), rot=(math.radians(24), 0, 0), mat=mat_workbulb)

    # 4. Emerged Origin-Locked Elevator Cage at 0m (same industrial cage as Shot 1 & Shot 4!)
    build_industrial_elevator_cage(col_head, "Surface_EmergedElevatorCage",
                                   origin=(0.0, 0.0, 0.0), rot_z=0.0,
                                   gate_open=0.62, with_sparks=False, with_radar_and_lever=True, animate_lamp=True)

    # 5. Prominent Front-Left Portal Rotating Red Industrial Warning Beacon!
    beacon_piv = bpy.data.objects.new("Headframe_WarningBeacon_Pivot", None)
    col_head.objects.link(beacon_piv)
    beacon_piv.location = (-1.64, -1.92, 2.98)
    lcp.add_box(col_head, "Beacon_Bracket", (0.22, 0.34, 0.08), loc=(0.0, 0.18, -0.08), mat=mat_steel, parent=beacon_piv)
    lcp.add_cyl(col_head, "Beacon_Base", 0.10, 0.12, 16, loc=(0, 0, -0.03), mat=mat_steel, parent=beacon_piv)
    lcp.add_cyl(col_head, "Beacon_RedDome", 0.095, 0.22, 18, loc=(0, 0, 0.13), mat=mat_beacon_red, parent=beacon_piv)
    ld_b = bpy.data.lights.new("Beacon_SweepSpot", type='SPOT')
    ld_b.energy = 1400.0; ld_b.color = (1.0, 0.10, 0.08); ld_b.spot_size = math.radians(66.0); ld_b.spot_blend = 0.65
    lo_b = bpy.data.objects.new("Beacon_SweepSpot", ld_b)
    col_lit.objects.link(lo_b); lo_b.parent = beacon_piv; lo_b.location = (0, 0, 0.13)
    lo_b.rotation_euler = (math.radians(74.0), 0.0, math.radians(-135.0))
    ld_bp = bpy.data.lights.new("Beacon_GlowPoint", type='POINT')
    ld_bp.energy = 180.0; ld_bp.color = (1.0, 0.12, 0.08); ld_bp.shadow_soft_size = 0.25
    lo_bp = bpy.data.objects.new("Beacon_GlowPoint", ld_bp)
    col_lit.objects.link(lo_bp); lo_bp.parent = beacon_piv; lo_bp.location = (0, -0.08, 0.15)

    scene.frame_start = 1; scene.frame_end = 150
    for fr in (1, 91, 151):
        beacon_piv.rotation_euler = (0.0, 0.0, ((fr - 1) / 90.0) * math.tau)
        beacon_piv.keyframe_insert(data_path="rotation_euler", frame=fr)
    val_spread.outputs[0].default_value = 0.05; val_spread.outputs[0].keyframe_insert("default_value", frame=1)
    val_spread.outputs[0].default_value = 0.78; val_spread.outputs[0].keyframe_insert("default_value", frame=110)
    val_spread.outputs[0].default_value = 1.00; val_spread.outputs[0].keyframe_insert("default_value", frame=150)

    # 6. Final Twist Hero Props: 3 Twitching Tissue Samples + Seamless Radial-Faded Wet Dark-Ichor Contact Pools!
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
        bpy.ops.mesh.primitive_circle_add(vertices=48, radius=0.26 * sc_b, fill_type='TRIFAN', location=(sl[0], sl[1], 0.003))
        po = bpy.context.active_object
        po.name = f"S05_IchorPool_{si + 1:02d}"
        po.data.materials.append(mat_ooze)
        lcp.link_exclusive(po, col_twist)

    ld_ts = bpy.data.lights.new("Lit_Samples_CrimsonPulse", type='POINT')
    ld_ts.energy = 14.0; ld_ts.color = (0.95, 0.12, 0.07); ld_ts.shadow_soft_size = 0.28
    lo_ts = bpy.data.objects.new("Lit_Samples_CrimsonPulse", ld_ts)
    col_lit.objects.link(lo_ts); lo_ts.location = (0.16, -1.55, 0.32)

    # 7. Fine Night-Rain Streaks ONLY Outside/At the Arched Mine Entrance Mouth (NOT raining through the rock ceiling!)
    mat_rain = lcp.make_pbr_mat("EP03_RainStreak_Mat", "#9CBEE0", roughness=0.05, emission_hex="#6D96C4", emission_strength=0.65)
    rng = random.Random(909)
    for ri in range(60):
        rx = rng.uniform(-15.5, -10.2); ry = rng.uniform(-4.4, 1.4); rz = rng.uniform(0.3, 4.8)
        lcp.add_box(col_twist, f"RainDropStreak_{ri:02d}", (0.0035, 0.0035, rng.uniform(0.30, 0.65)),
                    loc=(rx, ry, rz), rot=(math.radians(10), math.radians(-8), 0), mat=mat_rain)

    # 8. Upper-Level Mine Entrance Lighting:
    #    - Cool stormy night-blue moonlight spilling IN through the left cave mouth (controlled so rock never blows out!)
    #    - Cold white industrial work floodlight mounted above the steel elevator portal!
    #    - Subtle cool cavern bounce so damp grey rock walls & stalactites read crisp on mobile!
    lcp._add_area(col_lit, "Lit_NightRain_MoonKey",   (-13.0, -1.4, 3.3), (68, 0, -82), 1150.0, 4.6, (0.42, 0.66, 1.0))
    lcp._add_area(col_lit, "Lit_Headframe_WorkFlood", ( 0.0, -2.05, 3.35), (20, 0,   0),  460.0, 1.5, (0.76, 0.88, 1.0))
    lcp._add_area(col_lit, "Lit_MineMouth_RimSpill",  (-8.2, -2.2, 2.6),  (68, 0, -72),  260.0, 2.6, (0.48, 0.72, 1.0))

    ld_cav = bpy.data.lights.new("Lit_UpperCavern_Bounce", type='POINT')
    ld_cav.energy = 110.0; ld_cav.color = (0.54, 0.68, 0.90); ld_cav.shadow_soft_size = 1.6
    lo_cav = bpy.data.objects.new("Lit_UpperCavern_Bounce", ld_cav)
    col_lit.objects.link(lo_cav); lo_cav.location = (2.4, -4.8, 2.9)

    cams = [
        lcp._add_cam(col_lit, "Cam_01_S05_Headframe_NightRain",          ( 3.35, -6.20, 1.75), (-1.10, -0.75, 1.55), lens=24.0),
        lcp._add_cam(col_lit, "Cam_02_S05_Samples_CrimsonSpread_Macro",  ( 0.56, -2.85, 0.58), ( 0.16, -1.55, 0.00), lens=44.0),
        lcp._add_cam(col_lit, "Cam_03_S05_CageInterior_Exhausted",       ( 0.46, -1.35, 1.05), (-0.10,  0.65, 0.48), lens=26.0),
        lcp._add_cam(col_lit, "Cam_04_Surface_Overview",                 ( 4.60, -7.40, 2.40), (-2.20, -1.20, 1.65), lens=22.0),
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
    only_c = ("--only-c" in argv)
    os.makedirs(PREVIEW_DIR, exist_ok=True)
    lcp.ensure_ui_textures()

    if not only_c:
        build_scene_a_crimson_cavern(skip_render=skip_render)
        build_scene_b_elevator_shaft(skip_render=skip_render)
    build_scene_c_surface_headframe(skip_render=skip_render)
    print("\nEP03 MASTER ENVIRONMENTS (V2 PHOTOREAL) BUILT SUCCESSFULLY!")


if __name__ == "__main__":
    main()
