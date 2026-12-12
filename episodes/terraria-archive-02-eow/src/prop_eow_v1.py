"""
Eater of Worlds (世界吞噬怪) — Cinema-Grade Modular 3-Piece Biological Boss Generator (V3.5)
Episode: Terraria Reality Anomaly Archive #02 (Eater of Worlds)
Blender: 5.3.1 (EEVEE & Cycles compatible)

Strictly aligned to:
  - episodes/terraria-archive-02-eow/storyboard_refs/ref_01_eow_anatomy_sheet.jpg
  - episodes/terraria-archive-02-eow/official_sprites/Eater_of_Worlds_full_zoom.png
  - episodes/terraria-archive-02-eow/EP02_SCRIPT_AND_DESIGN.md

Modular 3-Piece Reusable Boss Architecture:
  1. `EoW_Head_Mesh` + animated `EoW_Mandible_L_Mesh` / `EoW_Mandible_R_Mesh`
     - Elongated 3-ring segmented armored worm head
     - 1 HUGE forward-sloping brow eye + 2 flanking temple eyes (exact surface-mounted!)
     - Wide-sweeping stag-beetle fluted bone pincers with inward biting serrations + 4 inner fangs
  2. `EoW_Body_Mesh` (1 shared linked Mesh Data instanced across all 70 middle segments!)
     - Interlocking corrugated worm ring with deep sculpted annular creases & fleshy musculature
     - STRICTLY 5 yellow-green eyes (1 huge central dorsal + 4 large corner shoulder eyes in tight X-cluster)
     - Bilateral flank spines cleanly clear of every eye socket
  3. `EoW_Tail_Mesh`
     - 3 telescoping wrinkled rings tapering seamlessly into a longitudinally fluted chitin-horn stinger
     - STRICTLY symmetrical inverted-triangle 3-eye layout (1 large front dorsal + 2 symmetrical mid-tail eyes)
"""

import os
import math
import bmesh
import bpy
from mathutils import Vector, Matrix

_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
_CANDIDATE_EP = os.path.dirname(_THIS_DIR)
if os.path.basename(_CANDIDATE_EP) == "terraria-archive-02-eow":
    EP_DIR = _CANDIDATE_EP
else:
    EP_DIR = os.path.join(os.path.dirname(os.path.dirname(_THIS_DIR)), "episodes", "terraria-archive-02-eow")
    if not os.path.isdir(EP_DIR):
        EP_DIR = _THIS_DIR
OUT_SHOWCASE_BLEND = os.path.join(EP_DIR, "eow_showcase.blend")
SCRATCH_DIR = os.path.join(EP_DIR, "previews")
os.makedirs(SCRATCH_DIR, exist_ok=True)


# ---------------------------------------------------------------------------
# Deterministic 3D fBm noise for organic biological sculpting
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

    def lrp(a, b, t):
        return a + (b - a) * t

    x00 = lrp(_hash3(ix, iy, iz), _hash3(ix + 1, iy, iz), ux)
    x10 = lrp(_hash3(ix, iy + 1, iz), _hash3(ix + 1, iy + 1, iz), ux)
    x01 = lrp(_hash3(ix, iy, iz + 1), _hash3(ix + 1, iy, iz + 1), ux)
    x11 = lrp(_hash3(ix, iy + 1, iz + 1), _hash3(ix + 1, iy + 1, iz + 1), ux)
    return lrp(lrp(x00, x10, uy), lrp(x01, x11, uy), uz)


def fbm3(x, y, z, octaves=3):
    v, amp, freq = 0.0, 0.55, 1.0
    for _ in range(octaves):
        v += amp * _vnoise3(x * freq, y * freq, z * freq)
        freq *= 2.07
        amp *= 0.48
    return v


def hex_rgba(h, a=1.0):
    h = h.lstrip('#')
    r, g, b = (int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))

    def s2l(c):
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    return (s2l(r), s2l(g), s2l(b), a)


def surface_eye_frame(radius_fn, y_min, y_max, y, ang_deg, out_offset=0.015):
    """
    Compute the EXACT shell surface position AND true 3D outward surface normal (including
    longitudinal taper dr/dy!) so every eye on Head, Body & Tail sits strictly on the carapace
    surface with zero buried eyelids and zero floating seams!
    ang_deg: 90 = top dorsal (+Z), 0 = right (+X), 180 = left (-X).
    """
    ty = max(0.0, min(1.0, (y - y_min) / max(1e-5, y_max - y_min)))
    r, z_off, flat_z = radius_fn(ty, y)

    # Numerical derivative along Y for exact slope-following surface normal!
    dy = 0.02
    ty_p = max(0.0, min(1.0, (y + dy - y_min) / max(1e-5, y_max - y_min)))
    ty_m = max(0.0, min(1.0, (y - dy - y_min) / max(1e-5, y_max - y_min)))
    rp, zp, fzp = radius_fn(ty_p, y + dy)
    rm, zm, fzm = radius_fn(ty_m, y - dy)

    ang = math.radians(ang_deg)
    ca, sa = math.cos(ang), math.sin(ang)

    p = Vector((ca * r, y, z_off + sa * r * flat_z))
    pp = Vector((ca * rp, y + dy, zp + sa * rp * fzp))
    pm = Vector((ca * rm, y - dy, zm + sa * rm * fzm))

    tan_y = (pp - pm).normalized()
    # Tangent along increasing angle (counter-clockwise looking from -Y -> +Y)
    tan_a = Vector((-sa * r, 0.0, ca * r * flat_z)).normalized()
    # Outward normal = tan_a x tan_y (verify: at ang=90 (top), tan_a=(-1,0,0), tan_y=(0,1,0) -> (0,0,-1); so tan_y x tan_a = (0,0,+1)!)
    n = tan_y.cross(tan_a).normalized()
    return p + n * out_offset, n


# ---------------------------------------------------------------------------
# 1. V3.5 Cinema Organic Horror Shaders (NO mirror-square blobs, deep crevice contrast!)
# ---------------------------------------------------------------------------
def make_eow_chitin_flesh_mat(name="EoW_ChitinFlesh_Mat"):
    """
    Deeply furrowed rotting purple-brown-taupe worm hide strictly matching `ref_01_eow_anatomy_sheet.jpg`:
      - Crevices: deep necrotic dark plum-espresso (#14090D -> #321E24)
      - Midtones: damp bruised grey-mauve-brown hide (#543E44 -> #755D62)
      - Ridge crests: pale damp weathered dead-flesh (#8D7579)
      - Broken micro-organic moisture glints ONLY along raised ridges (ZERO giant white square reflections!)
    """
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name)
    nt = mat.node_tree
    bsdf = next((n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'), None)

    tc = nt.nodes.new("ShaderNodeTexCoord")
    geom = nt.nodes.new("ShaderNodeNewGeometry")

    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = 8
    ao.inputs["Distance"].default_value = 0.28

    # 1. Circumferential sinew & wrinkled worm skin folds
    mp_fold = nt.nodes.new("ShaderNodeMapping")
    mp_fold.inputs["Scale"].default_value = (3.6, 10.5, 3.6)
    nt.links.new(tc.outputs["Object"], mp_fold.inputs["Vector"])

    n_fold = nt.nodes.new("ShaderNodeTexNoise")
    n_fold.inputs["Scale"].default_value = 2.8
    n_fold.inputs["Detail"].default_value = 14.0
    n_fold.inputs["Roughness"].default_value = 0.76
    n_fold.inputs["Distortion"].default_value = 3.4
    nt.links.new(mp_fold.outputs["Vector"], n_fold.inputs["Vector"])

    # 2. Organic fleshy mottling & dark necrosis blotches
    n_mottle = nt.nodes.new("ShaderNodeTexNoise")
    n_mottle.inputs["Scale"].default_value = 5.5
    n_mottle.inputs["Detail"].default_value = 12.0
    n_mottle.inputs["Roughness"].default_value = 0.72
    n_mottle.inputs["Distortion"].default_value = 2.6
    nt.links.new(tc.outputs["Object"], n_mottle.inputs["Vector"])

    # 3. Fine organic skin pores / pitted scar dimples
    n_pore = nt.nodes.new("ShaderNodeTexNoise")
    n_pore.inputs["Scale"].default_value = 30.0
    n_pore.inputs["Detail"].default_value = 10.0
    n_pore.inputs["Roughness"].default_value = 0.68
    n_pore.inputs["Distortion"].default_value = 1.8
    nt.links.new(tc.outputs["Object"], n_pore.inputs["Vector"])

    # 4. Micro wet dermis grain
    n_micro = nt.nodes.new("ShaderNodeTexNoise")
    n_micro.inputs["Scale"].default_value = 82.0
    n_micro.inputs["Detail"].default_value = 8.0
    nt.links.new(tc.outputs["Object"], n_micro.inputs["Vector"])

    # Deep crevice occlusion mask (AO + Geometry Pointiness!)
    pt = nt.nodes.new("ShaderNodeMapRange")
    pt.clamp = True
    pt.inputs["From Min"].default_value = 0.460
    pt.inputs["From Max"].default_value = 0.545
    pt.inputs["To Min"].default_value = 0.0
    pt.inputs["To Max"].default_value = 1.0
    nt.links.new(geom.outputs["Pointiness"], pt.inputs["Value"])

    ao_rng = nt.nodes.new("ShaderNodeMapRange")
    ao_rng.clamp = True
    ao_rng.inputs["From Min"].default_value = 0.28
    ao_rng.inputs["From Max"].default_value = 0.94
    ao_rng.inputs["To Min"].default_value = 0.0
    ao_rng.inputs["To Max"].default_value = 1.0
    nt.links.new(ao.outputs["AO"], ao_rng.inputs["Value"])

    m_cav = nt.nodes.new("ShaderNodeMath")
    m_cav.operation = 'MULTIPLY'
    nt.links.new(ao_rng.outputs["Result"], m_cav.inputs[0])
    nt.links.new(pt.outputs["Result"], m_cav.inputs[1])

    m_col1 = nt.nodes.new("ShaderNodeMath")
    m_col1.operation = 'MULTIPLY_ADD'
    m_col1.inputs[1].default_value = 0.60
    nt.links.new(m_cav.outputs["Value"], m_col1.inputs[0])

    m_col2 = nt.nodes.new("ShaderNodeMath")
    m_col2.operation = 'MULTIPLY'
    m_col2.inputs[1].default_value = 0.40
    nt.links.new(n_mottle.outputs["Fac"], m_col2.inputs[0])
    nt.links.new(m_col2.outputs["Value"], m_col1.inputs[2])

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    e0 = ramp.color_ramp.elements[0]; e0.position = 0.16; e0.color = hex_rgba("#14090D")  # Deep dark necrotic crease
    e1 = ramp.color_ramp.elements.new(0.42); e1.color = hex_rgba("#38242A")              # Damp purple-brown hide
    e2 = ramp.color_ramp.elements.new(0.68); e2.color = hex_rgba("#5C464C")              # Gritty fleshy mauve midtone
    e3 = ramp.color_ramp.elements[3]; e3.position = 0.90; e3.color = hex_rgba("#846D71") # Pale dry-flesh crest
    nt.links.new(m_col1.outputs["Value"], ramp.inputs["Fac"])

    cr_w = nt.nodes.new("ShaderNodeMapRange")
    cr_w.clamp = True
    cr_w.inputs["From Min"].default_value = 0.25
    cr_w.inputs["From Max"].default_value = 0.72
    cr_w.inputs["To Min"].default_value = 0.62
    cr_w.inputs["To Max"].default_value = 1.08
    nt.links.new(n_fold.outputs["Fac"], cr_w.inputs["Value"])

    mix_col = nt.nodes.new("ShaderNodeMix")
    mix_col.data_type = 'RGBA'
    mix_col.blend_type = 'MULTIPLY'
    mix_col.inputs["Factor"].default_value = 0.82
    nt.links.new(ramp.outputs["Color"], mix_col.inputs["A"])
    nt.links.new(cr_w.outputs["Result"], mix_col.inputs["B"])
    nt.links.new(mix_col.outputs["Result"], bsdf.inputs["Base Color"])

    # Wet rotting mucous-chitin contrast matching ref_01 (glossy wet ridges 0.30..0.68 + broken micro-slime Coat!)
    bsdf.inputs["Specular IOR Level"].default_value = 0.44
    r_map = nt.nodes.new("ShaderNodeMapRange")
    r_map.clamp = True
    r_map.inputs["From Min"].default_value = 0.25
    r_map.inputs["From Max"].default_value = 0.75
    r_map.inputs["To Min"].default_value = 0.28
    r_map.inputs["To Max"].default_value = 0.68
    nt.links.new(n_fold.outputs["Fac"], r_map.inputs["Value"])
    nt.links.new(r_map.outputs["Result"], bsdf.inputs["Roughness"])

    if "Coat Weight" in bsdf.inputs:
        c_map = nt.nodes.new("ShaderNodeMapRange")
        c_map.clamp = True
        c_map.inputs["From Min"].default_value = 0.38
        c_map.inputs["From Max"].default_value = 0.74
        c_map.inputs["To Min"].default_value = 0.14
        c_map.inputs["To Max"].default_value = 0.56
        nt.links.new(n_pore.outputs["Fac"], c_map.inputs["Value"])
        nt.links.new(c_map.outputs["Result"], bsdf.inputs["Coat Weight"])
        bsdf.inputs["Coat Roughness"].default_value = 0.18

    if "Subsurface Weight" in bsdf.inputs:
        bsdf.inputs["Subsurface Weight"].default_value = 0.16
        if "Subsurface Scale" in bsdf.inputs:
            bsdf.inputs["Subsurface Scale"].default_value = 0.024
        if "Subsurface Radius" in bsdf.inputs:
            bsdf.inputs["Subsurface Radius"].default_value = (0.48, 0.18, 0.22)

    b1 = nt.nodes.new("ShaderNodeBump")
    b1.inputs["Strength"].default_value = 0.88
    b1.inputs["Distance"].default_value = 0.030
    nt.links.new(n_fold.outputs["Fac"], b1.inputs["Height"])

    b2 = nt.nodes.new("ShaderNodeBump")
    b2.inputs["Strength"].default_value = 0.44
    b2.inputs["Distance"].default_value = 0.012
    nt.links.new(n_pore.outputs["Fac"], b2.inputs["Height"])
    nt.links.new(b1.outputs["Normal"], b2.inputs["Normal"])

    b3 = nt.nodes.new("ShaderNodeBump")
    b3.inputs["Strength"].default_value = 0.26
    b3.inputs["Distance"].default_value = 0.005
    nt.links.new(n_micro.outputs["Fac"], b3.inputs["Height"])
    nt.links.new(b2.outputs["Normal"], b3.inputs["Normal"])
    nt.links.new(b3.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def make_eow_eyelid_rim_mat(name="EoW_EyelidRim_Mat"):
    """
    Seamless wrinkled inner fleshy eyelid hood & wet crimson-maroon tear lip matching `ref_01`:
      - Outer collar faces use `EoW_ChitinFlesh_Mat` directly so there is ZERO material seam on the skin!
      - This shader colors ONLY the inner sculpted fleshy hood (UV.y 0.42 -> 1.00):
        dark bruised mauve-flesh (#4E383E) -> wet dark-crimson conjunctiva hugging the eyeball (#5E1D24)
    """
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name)
    nt = mat.node_tree
    bsdf = next((n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'), None)

    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["UV"], sep.inputs["Vector"])

    mp_rad = nt.nodes.new("ShaderNodeMapping")
    mp_rad.inputs["Scale"].default_value = (14.0, 3.0, 1.0)
    nt.links.new(tc.outputs["UV"], mp_rad.inputs["Vector"])

    n_wrink = nt.nodes.new("ShaderNodeTexNoise")
    n_wrink.inputs["Scale"].default_value = 3.2
    n_wrink.inputs["Detail"].default_value = 12.0
    n_wrink.inputs["Distortion"].default_value = 1.6
    nt.links.new(mp_rad.outputs["Vector"], n_wrink.inputs["Vector"])

    n_skin = nt.nodes.new("ShaderNodeTexNoise")
    n_skin.inputs["Scale"].default_value = 16.0
    n_skin.inputs["Detail"].default_value = 10.0
    n_skin.inputs["Distortion"].default_value = 2.2
    nt.links.new(tc.outputs["Object"], n_skin.inputs["Vector"])

    cr = nt.nodes.new("ShaderNodeValToRGB")
    cr.color_ramp.elements[0].position = 0.35; cr.color_ramp.elements[0].color = hex_rgba("#523C42")
    e1 = cr.color_ramp.elements.new(0.64); e1.color = hex_rgba("#48282E")
    cr.color_ramp.elements[2].position = 0.90; cr.color_ramp.elements[2].color = hex_rgba("#621D24")
    nt.links.new(sep.outputs["Y"], cr.inputs["Fac"])

    mr_n = nt.nodes.new("ShaderNodeMapRange")
    mr_n.clamp = True
    mr_n.inputs["From Min"].default_value = 0.22; mr_n.inputs["From Max"].default_value = 0.78
    mr_n.inputs["To Min"].default_value = 0.56; mr_n.inputs["To Max"].default_value = 1.12
    nt.links.new(n_wrink.outputs["Fac"], mr_n.inputs["Value"])

    mix_c = nt.nodes.new("ShaderNodeMix")
    mix_c.data_type = 'RGBA'
    mix_c.blend_type = 'MULTIPLY'
    mix_c.inputs["Factor"].default_value = 0.84
    nt.links.new(cr.outputs["Color"], mix_c.inputs["A"])
    nt.links.new(mr_n.outputs["Result"], mix_c.inputs["B"])
    nt.links.new(mix_c.outputs["Result"], bsdf.inputs["Base Color"])

    bsdf.inputs["Roughness"].default_value = 0.42
    bsdf.inputs["Specular IOR Level"].default_value = 0.36
    if "Coat Weight" in bsdf.inputs:
        mr_c = nt.nodes.new("ShaderNodeMapRange")
        mr_c.clamp = True
        mr_c.inputs["From Min"].default_value = 0.58; mr_c.inputs["From Max"].default_value = 0.94
        mr_c.inputs["To Min"].default_value = 0.08; mr_c.inputs["To Max"].default_value = 0.55
        nt.links.new(sep.outputs["Y"], mr_c.inputs["Value"])
        nt.links.new(mr_c.outputs["Result"], bsdf.inputs["Coat Weight"])
        bsdf.inputs["Coat Roughness"].default_value = 0.14

    if "Subsurface Weight" in bsdf.inputs:
        bsdf.inputs["Subsurface Weight"].default_value = 0.22
        if "Subsurface Scale" in bsdf.inputs:
            bsdf.inputs["Subsurface Scale"].default_value = 0.020

    b1 = nt.nodes.new("ShaderNodeBump")
    b1.inputs["Strength"].default_value = 0.76
    b1.inputs["Distance"].default_value = 0.015
    nt.links.new(n_wrink.outputs["Fac"], b1.inputs["Height"])

    b2 = nt.nodes.new("ShaderNodeBump")
    b2.inputs["Strength"].default_value = 0.42
    b2.inputs["Distance"].default_value = 0.008
    nt.links.new(n_skin.outputs["Fac"], b2.inputs["Height"])
    nt.links.new(b1.outputs["Normal"], b2.inputs["Normal"])
    nt.links.new(b2.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def make_eow_inner_maw_mat(name="EoW_InnerMaw_Mat"):
    """Dark wet necrotic throat & fleshy inner mouth cavity."""
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name)
    nt = mat.node_tree
    bsdf = next((n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'), None)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    n1 = nt.nodes.new("ShaderNodeTexNoise")
    n1.inputs["Scale"].default_value = 11.0
    n1.inputs["Detail"].default_value = 10.0
    n1.inputs["Distortion"].default_value = 1.8
    nt.links.new(tc.outputs["Object"], n1.inputs["Vector"])
    cr = nt.nodes.new("ShaderNodeValToRGB")
    cr.color_ramp.elements[0].position = 0.25; cr.color_ramp.elements[0].color = hex_rgba("#0A0305")
    cr.color_ramp.elements[1].position = 0.78; cr.color_ramp.elements[1].color = hex_rgba("#2E0C12")
    nt.links.new(n1.outputs["Fac"], cr.inputs["Fac"])
    nt.links.new(cr.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.24
    bsdf.inputs["Specular IOR Level"].default_value = 0.36
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.62
    bump.inputs["Distance"].default_value = 0.014
    nt.links.new(n1.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def make_eow_bone_mandible_mat(name="EoW_BoneMandible_Mat", is_spine=False):
    """Weathered fluted枯黄 bone mandibles & dark-rooted chitin spines/tail stinger (ref_01 exact!)."""
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name)
    nt = mat.node_tree
    bsdf = next((n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'), None)

    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["UV"], sep.inputs["Vector"])

    mp_fl = nt.nodes.new("ShaderNodeMapping")
    mp_fl.inputs["Scale"].default_value = (24.0, 2.2, 1.0)
    nt.links.new(tc.outputs["UV"], mp_fl.inputs["Vector"])

    n_fl = nt.nodes.new("ShaderNodeTexNoise")
    n_fl.inputs["Scale"].default_value = 4.2
    n_fl.inputs["Detail"].default_value = 10.0
    n_fl.inputs["Roughness"].default_value = 0.76
    nt.links.new(mp_fl.outputs["Vector"], n_fl.inputs["Vector"])

    n_chip = nt.nodes.new("ShaderNodeTexNoise")
    n_chip.inputs["Scale"].default_value = 18.0
    n_chip.inputs["Detail"].default_value = 8.0
    nt.links.new(tc.outputs["Object"], n_chip.inputs["Vector"])

    m_off = nt.nodes.new("ShaderNodeMath")
    m_off.operation = 'MULTIPLY_ADD'
    m_off.inputs[1].default_value = 0.16
    m_off.inputs[2].default_value = -0.08
    nt.links.new(n_fl.outputs["Fac"], m_off.inputs[0])

    v_t = nt.nodes.new("ShaderNodeMath")
    v_t.operation = 'ADD'
    v_t.use_clamp = True
    nt.links.new(sep.outputs["Y"], v_t.inputs[0])
    nt.links.new(m_off.outputs["Value"], v_t.inputs[1])

    cr = nt.nodes.new("ShaderNodeValToRGB")
    if is_spine:
        e0 = cr.color_ramp.elements[0]; e0.position = 0.10; e0.color = hex_rgba("#3D282E")
        e1 = cr.color_ramp.elements.new(0.42); e1.color = hex_rgba("#604941")
        e2 = cr.color_ramp.elements.new(0.75); e2.color = hex_rgba("#8A7561")
        e3 = cr.color_ramp.elements[3]; e3.position = 0.96; e3.color = hex_rgba("#A8967E")
    else:
        e0 = cr.color_ramp.elements[0]; e0.position = 0.08; e0.color = hex_rgba("#361B1C")
        e1 = cr.color_ramp.elements.new(0.28); e1.color = hex_rgba("#735C37")
        e2 = cr.color_ramp.elements.new(0.62); e2.color = hex_rgba("#AE9866")
        e3 = cr.color_ramp.elements[3]; e3.position = 0.92; e3.color = hex_rgba("#D2C49A")
    nt.links.new(v_t.outputs["Value"], cr.inputs["Fac"])

    g_map = nt.nodes.new("ShaderNodeMapRange")
    g_map.clamp = True
    g_map.inputs["From Min"].default_value = 0.25; g_map.inputs["From Max"].default_value = 0.72
    g_map.inputs["To Min"].default_value = 0.46; g_map.inputs["To Max"].default_value = 1.05
    nt.links.new(n_fl.outputs["Fac"], g_map.inputs["Value"])

    mix_g = nt.nodes.new("ShaderNodeMix")
    mix_g.data_type = 'RGBA'
    mix_g.blend_type = 'MULTIPLY'
    mix_g.inputs["Factor"].default_value = 0.88
    nt.links.new(cr.outputs["Color"], mix_g.inputs["A"])
    nt.links.new(g_map.outputs["Result"], mix_g.inputs["B"])
    nt.links.new(mix_g.outputs["Result"], bsdf.inputs["Base Color"])

    bsdf.inputs["Roughness"].default_value = 0.50 if not is_spine else 0.46
    bsdf.inputs["Specular IOR Level"].default_value = 0.30
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.14
        bsdf.inputs["Coat Roughness"].default_value = 0.30

    b1 = nt.nodes.new("ShaderNodeBump")
    b1.inputs["Strength"].default_value = 0.82
    b1.inputs["Distance"].default_value = 0.016
    nt.links.new(n_fl.outputs["Fac"], b1.inputs["Height"])

    b2 = nt.nodes.new("ShaderNodeBump")
    b2.inputs["Strength"].default_value = 0.30
    b2.inputs["Distance"].default_value = 0.006
    nt.links.new(n_chip.outputs["Fac"], b2.inputs["Height"])
    nt.links.new(b1.outputs["Normal"], b2.inputs["Normal"])
    nt.links.new(b2.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def make_eow_eyeball_mat(name="EoW_Eyeball_YellowGreen_Mat", awake_glow=0.22):
    """Exact ref_01 sickly yellow-green anatomical eyeball with keyframeable `EoW_Eye_Awake_Glow` node."""
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name)
    nt = mat.node_tree
    bsdf = next((n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'), None)

    tc = nt.nodes.new("ShaderNodeTexCoord")
    sub_c = nt.nodes.new("ShaderNodeVectorMath")
    sub_c.operation = 'SUBTRACT'
    sub_c.inputs[1].default_value = (0.5, 0.5, 0.0)
    nt.links.new(tc.outputs["UV"], sub_c.inputs[0])

    len_r = nt.nodes.new("ShaderNodeVectorMath")
    len_r.operation = 'LENGTH'
    nt.links.new(sub_c.outputs["Vector"], len_r.inputs[0])

    r_norm = nt.nodes.new("ShaderNodeMath")
    r_norm.operation = 'MULTIPLY'
    r_norm.inputs[1].default_value = 2.0
    nt.links.new(len_r.outputs["Value"], r_norm.inputs[0])

    n_iris = nt.nodes.new("ShaderNodeTexNoise")
    n_iris.inputs["Scale"].default_value = 34.0
    n_iris.inputs["Detail"].default_value = 10.0
    n_iris.inputs["Distortion"].default_value = 1.4
    nt.links.new(tc.outputs["UV"], n_iris.inputs["Vector"])

    n_vein_warp = nt.nodes.new("ShaderNodeTexNoise")
    n_vein_warp.inputs["Scale"].default_value = 7.0
    n_vein_warp.inputs["Detail"].default_value = 6.0
    nt.links.new(tc.outputs["UV"], n_vein_warp.inputs["Vector"])

    mix_warp = nt.nodes.new("ShaderNodeMix")
    mix_warp.data_type = 'VECTOR'
    mix_warp.inputs["Factor"].default_value = 0.08
    nt.links.new(tc.outputs["UV"], mix_warp.inputs["A"])
    nt.links.new(n_vein_warp.outputs["Color"], mix_warp.inputs["B"])

    vor_vein = nt.nodes.new("ShaderNodeTexVoronoi")
    vor_vein.feature = 'DISTANCE_TO_EDGE'
    vor_vein.inputs["Scale"].default_value = 13.0
    nt.links.new(mix_warp.outputs["Result"], vor_vein.inputs["Vector"])

    r_jit = nt.nodes.new("ShaderNodeMath")
    r_jit.operation = 'MULTIPLY_ADD'
    r_jit.inputs[1].default_value = 0.028
    r_jit.inputs[2].default_value = -0.014
    nt.links.new(n_iris.outputs["Fac"], r_jit.inputs[0])

    r_final = nt.nodes.new("ShaderNodeMath")
    r_final.operation = 'ADD'
    r_final.use_clamp = True
    nt.links.new(r_norm.outputs["Value"], r_final.inputs[0])
    nt.links.new(r_jit.outputs["Value"], r_final.inputs[1])

    cr = nt.nodes.new("ShaderNodeValToRGB")
    e0 = cr.color_ramp.elements[0]; e0.position = 0.110; e0.color = hex_rgba("#020202")
    e1 = cr.color_ramp.elements.new(0.140); e1.color = hex_rgba("#3F4E0E")
    e2 = cr.color_ramp.elements.new(0.235); e2.color = hex_rgba("#9DB23A")
    e3 = cr.color_ramp.elements.new(0.330); e3.color = hex_rgba("#465319")
    e4 = cr.color_ramp.elements.new(0.370); e4.color = hex_rgba("#C5C398")
    e5 = cr.color_ramp.elements.new(0.680); e5.color = hex_rgba("#9B8E72")
    e6 = cr.color_ramp.elements[6]; e6.position = 0.880; e6.color = hex_rgba("#60282C")
    nt.links.new(r_final.outputs["Value"], cr.inputs["Fac"])

    cr_v = nt.nodes.new("ShaderNodeValToRGB")
    cr_v.color_ramp.elements[0].position = 0.0; cr_v.color_ramp.elements[0].color = (1.0, 1.0, 1.0, 1.0)
    cr_v.color_ramp.elements[1].position = 0.038; cr_v.color_ramp.elements[1].color = (0.0, 0.0, 0.0, 1.0)
    nt.links.new(vor_vein.outputs["Distance"], cr_v.inputs["Fac"])

    mr_scl = nt.nodes.new("ShaderNodeMapRange")
    mr_scl.clamp = True
    mr_scl.inputs["From Min"].default_value = 0.40; mr_scl.inputs["From Max"].default_value = 0.68
    nt.links.new(r_norm.outputs["Value"], mr_scl.inputs["Value"])

    mul_v = nt.nodes.new("ShaderNodeMath")
    mul_v.operation = 'MULTIPLY'
    nt.links.new(cr_v.outputs["Color"], mul_v.inputs[0])
    nt.links.new(mr_scl.outputs["Result"], mul_v.inputs[1])

    mul_v2 = nt.nodes.new("ShaderNodeMath")
    mul_v2.operation = 'MULTIPLY'
    mul_v2.inputs[1].default_value = 0.56
    nt.links.new(mul_v.outputs["Value"], mul_v2.inputs[0])

    mix_vein = nt.nodes.new("ShaderNodeMix")
    mix_vein.data_type = 'RGBA'
    mix_vein.inputs["B"].default_value = hex_rgba("#761B20")
    nt.links.new(mul_v2.outputs["Value"], mix_vein.inputs["Factor"])
    nt.links.new(cr.outputs["Color"], mix_vein.inputs["A"])
    nt.links.new(mix_vein.outputs["Result"], bsdf.inputs["Base Color"])

    bsdf.inputs["Roughness"].default_value = 0.05
    bsdf.inputs["IOR"].default_value = 1.42
    bsdf.inputs["Specular IOR Level"].default_value = 0.85
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 1.0
        bsdf.inputs["Coat Roughness"].default_value = 0.02

    cr_em = nt.nodes.new("ShaderNodeValToRGB")
    cr_em.color_ramp.elements[0].position = 0.120; cr_em.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
    em1 = cr_em.color_ramp.elements.new(0.175); em1.color = (1.0, 1.0, 1.0, 1.0)
    em2 = cr_em.color_ramp.elements.new(0.350); em2.color = (0.35, 0.35, 0.35, 1.0)
    cr_em.color_ramp.elements[3].position = 0.720; cr_em.color_ramp.elements[3].color = (0.05, 0.05, 0.05, 1.0)
    nt.links.new(r_final.outputs["Value"], cr_em.inputs["Fac"])

    val_awake = nt.nodes.new("ShaderNodeValue")
    val_awake.name = "EoW_Eye_Awake_Glow"
    val_awake.outputs[0].default_value = awake_glow

    mul_em = nt.nodes.new("ShaderNodeMath")
    mul_em.operation = 'MULTIPLY'
    nt.links.new(cr_em.outputs["Color"], mul_em.inputs[0])
    nt.links.new(val_awake.outputs[0], mul_em.inputs[1])

    nt.links.new(cr.outputs["Color"], bsdf.inputs["Emission Color"])
    nt.links.new(mul_em.outputs["Value"], bsdf.inputs["Emission Strength"])
    return mat


# ---------------------------------------------------------------------------
# 2. V3.5 Sculpted Biological Geometry Primitives
# ---------------------------------------------------------------------------
def _add_sunken_hooded_eye(bm, uv_layer, center, normal_dir, radius, mat_skin_idx, mat_eyelid_idx, mat_eye_idx, seed=1):
    """
    Sculpt a seamless raised fleshy volcano eyelid mound + curled inner wet crimson tear lip +
    bulbous glossy eyeball!
    Outer collar rings (0..1) share `mat_skin_idx` directly so there is ZERO pasted-patch seam!
    """
    n = normal_dir.normalized()
    ref_axis = Vector((0, 1, 0)) if abs(n.y) < 0.85 else Vector((1, 0, 0))
    u = (ref_axis - n * ref_axis.dot(n)).normalized()
    v = n.cross(u).normalized()
    basis = Matrix((
        (u.x, v.x, n.x, center.x),
        (u.y, v.y, n.y, center.y),
        (u.z, v.z, n.z, center.z),
        (0.0, 0.0, 0.0, 1.0),
    ))

    # A. Bulbous eyeball hemisphere cleanly recessed inside curled fleshy eyelids
    res_u, res_v = 26, 12
    rings = []
    z_recess = -radius * 0.14
    dome_scale = 0.96
    v_tip = bm.verts.new(basis @ Vector((0.0, 0.0, z_recess + radius * dome_scale)))
    for iv in range(1, res_v + 1):
        theta = (iv / res_v) * (math.pi * 0.54)
        sr = math.sin(theta) * radius
        cz = z_recess + math.cos(theta) * radius * dome_scale
        ring = []
        for iu in range(res_u):
            phi = (iu / res_u) * math.tau
            ring.append(bm.verts.new(basis @ Vector((math.cos(phi) * sr, math.sin(phi) * sr, cz))))
        rings.append(ring)

    def set_eye_uv(face):
        face.material_index = mat_eye_idx
        face.smooth = True
        for lp in face.loops:
            pl = basis.inverted() @ lp.vert.co
            r_xy = math.hypot(pl.x, pl.y) / max(1e-5, radius)
            ang = math.atan2(pl.y, pl.x)
            uv_r = min(0.495, 0.47 * (math.asin(min(1.0, r_xy)) / (math.pi * 0.5)))
            lp[uv_layer].uv = (0.5 + math.cos(ang) * uv_r, 0.5 + math.sin(ang) * uv_r)

    r0 = rings[0]
    for iu in range(res_u):
        set_eye_uv(bm.faces.new((v_tip, r0[iu], r0[(iu + 1) % res_u])))
    for iv in range(len(rings) - 1):
        ra, rb = rings[iv], rings[iv + 1]
        for iu in range(res_u):
            iu2 = (iu + 1) % res_u
            set_eye_uv(bm.faces.new((ra[iu], rb[iu], rb[iu2], ra[iu2])))

    # B. Seamless tight volcanic double-eyelid mound (outer skirt = mat_skin_idx, inner rolled lip = mat_eyelid_idx!)
    lid_u = 36
    # Profile: (radial_mult, height_z, uv_y, wrinkle_weight)
    profile = [
        (1.44, -0.44, 0.00, 0.25),  # Steep tight skirt plunging deeply into shell (mat_skin_idx -> ZERO brim seam!)
        (1.30,  0.04, 0.20, 0.75),  # Raised outer fleshy skin fold (mat_skin_idx)
        (1.19,  0.24, 0.42, 1.00),  # Outer brow ridge crest -> transition to bruised eyelid
        (1.08,  0.38, 0.65, 0.70),  # Swollen hooded upper/lower eyelid lip
        (0.97,  0.34, 0.84, 0.35),  # Inner rolled lid crest
        (0.88,  0.20, 0.96, 0.12),  # Thin dark wet crimson tear margin hugging sclera
        (0.84, -0.16, 1.00, 0.00),  # Deep socket wall behind eyeball
    ]
    p_rings = []
    for iu in range(lid_u):
        phi = (iu / lid_u) * math.tau
        cp, sp = math.cos(phi), math.sin(phi)
        almond_u = 1.15
        almond_v = 0.98
        crows = 0.068 * math.sin(phi * 11.0 + seed * 1.7) + 0.048 * math.cos(phi * 17.0 - seed)
        mound_noise = fbm3(cp * 2.5 + seed, sp * 2.5, seed * 0.7, 2)
        hood_thick = 1.0 + 0.16 * (sp * sp) + 0.10 * mound_noise

        ring = []
        for rm, hz, uvy, ww in profile:
            rx = cp * radius * (rm + ww * crows * 0.55) * almond_u
            ry = sp * radius * (rm + ww * crows * 0.55) * almond_v
            rz = radius * (hz * hood_thick + ww * crows * 0.38 - 0.05 * (cp * cp))
            ring.append((bm.verts.new(basis @ Vector((rx, ry, rz))), uvy))
        p_rings.append(ring)

    n_prof = len(profile)
    for iu in range(lid_u):
        ra = p_rings[iu]
        rb = p_rings[(iu + 1) % lid_u]
        for ip in range(n_prof - 1):
            va0, uvy0 = ra[ip]
            va1, uvy1 = ra[ip + 1]
            vb0, _ = rb[ip]
            vb1, _ = rb[ip + 1]
            f = bm.faces.new((va0, vb0, vb1, va1))
            # Rings 0->1 and 1->2 use exact carapace skin material for seamless organic transition!
            f.material_index = mat_skin_idx if ip < 2 else mat_eyelid_idx
            f.smooth = True
            u0, u1 = iu / lid_u, (iu + 1) / lid_u
            for lp, uv in zip(f.loops, [(u0, uvy0), (u1, uvy0), (u1, uvy1), (u0, uvy1)]):
                lp[uv_layer].uv = uv


def _add_curved_bone(bm, uv_layer, base_pos, dir_fwd, curve_dir, length, base_r,
                     curve_amt, mat_bone_idx, n_rings=14, n_sides=12, flute_amp=0.10, seed=1,
                     add_flesh_cuff=False, mat_skin_idx=0, curve_power=1.9, blade_xy=(0.82, 1.16)):
    """Sculpt curved, deeply fluted bone fang, chitin spine, or tail stinger with optional fleshy root cuff."""
    d_fwd = dir_fwd.normalized()
    d_curv = curve_dir - d_fwd * curve_dir.dot(d_fwd)
    if d_curv.length < 1e-4:
        d_curv = Vector((0, 0, 1)) if abs(d_fwd.z) < 0.9 else Vector((1, 0, 0))
    d_curv.normalize()
    d_side = d_fwd.cross(d_curv).normalized()

    rings = []
    for ir in range(n_rings + 1):
        t = ir / n_rings
        center = base_pos + d_fwd * (length * t) + d_curv * (length * curve_amt * (t ** curve_power))
        tan = (d_fwd + d_curv * (curve_amt * curve_power * (max(0.001, t) ** (curve_power - 1.0)))).normalized()
        n1 = d_side
        n2 = tan.cross(n1).normalized()

        rad = base_r * ((1.0 - t) ** 0.76) * (1.0 + 0.34 * math.exp(-((t / 0.14) ** 2)))
        if ir == n_rings:
            rad = max(0.003, base_r * 0.03)

        ring = []
        for isd in range(n_sides):
            ang = (isd / n_sides) * math.tau
            flute = 1.0 + flute_amp * math.cos(ang * 7.0 + seed) + 0.05 * math.sin(t * 20.0 + seed)
            rx = math.cos(ang) * rad * blade_xy[0] * flute
            ry = math.sin(ang) * rad * blade_xy[1] * flute
            ring.append(bm.verts.new(center + n1 * rx + n2 * ry))
        rings.append((t, ring))

    for ir in range(n_rings):
        t0, r0 = rings[ir]
        t1, r1 = rings[ir + 1]
        for isd in range(n_sides):
            is2 = (isd + 1) % n_sides
            f = bm.faces.new((r0[isd], r0[is2], r1[is2], r1[isd]))
            f.material_index = mat_skin_idx if (add_flesh_cuff and ir <= 1) else mat_bone_idx
            f.smooth = True
            u0, u1 = isd / n_sides, (isd + 1) / n_sides
            for lp, uv in zip(f.loops, [(u0, t0), (u1, t0), (u1, t1), (u0, t1)]):
                lp[uv_layer].uv = uv

    tip_v = bm.verts.new(base_pos + d_fwd * (length * 1.015) + d_curv * (length * curve_amt * 1.03))
    _, r_last = rings[-1]
    for isd in range(n_sides):
        f = bm.faces.new((r_last[isd], r_last[(isd + 1) % n_sides], tip_v))
        f.material_index = mat_bone_idx
        f.smooth = True
        for lp in f.loops:
            lp[uv_layer].uv = (isd / n_sides, 1.0)


def _add_stag_pincer_mandible(bm, uv_layer, side, mat_bone_idx, seed=70):
    """
    True cubic-Bézier sculpted stag-beetle / antlion bone pincer mandible strictly matching ref_01 top-left:
      - Mounted at head cheek (x = side * 0.26, y = 0.48, z = -0.10)
      - Sweeps forward & outward to x = side * 0.44, then curves cleanly INWARD to sharp tip at x = side * 0.14
        (leaving a wide menacing 0.28m open pincer gap between tips — NEVER colliding into a closed loop!)
      - Two sharp carved serration notches point strictly INWARD along the concave biting edge!
    """
    p0 = Vector((0.0, 0.0, 0.0))
    p1 = Vector((side * 0.19, 0.34, -0.02))
    p2 = Vector((side * 0.16, 0.68, -0.06))
    p3 = Vector((-side * 0.12, 0.86, -0.08))

    def bez(t):
        u = 1.0 - t
        return (u**3) * p0 + 3 * (u**2) * t * p1 + 3 * u * (t**2) * p2 + (t**3) * p3

    def bez_tan(t):
        u = 1.0 - t
        return (3 * (u**2) * (p1 - p0) + 6 * u * t * (p2 - p1) + 3 * (t**2) * (p3 - p2)).normalized()

    n_rings, n_sides = 22, 16
    rings = []
    for ir in range(n_rings + 1):
        t = ir / n_rings
        c = bez(t)
        tan = bez_tan(t)
        up = Vector((0, 0, 1))
        # EXACT inward normal: for side=+1 (Right) & tan≈+Y, up x tan = (-1,0,0) = INWARD!
        n_in = (up.cross(tan) * side).normalized()
        n_up = tan.cross(n_in * side).normalized()

        rad = 0.132 * ((1.0 - t) ** 0.75) * (1.0 + 0.18 * math.exp(-((t / 0.16) ** 2)))
        if ir == n_rings:
            rad = 0.004

        ring = []
        for isd in range(n_sides):
            ang = (isd / n_sides) * math.tau
            ca, sa = math.cos(ang), math.sin(ang)
            flute = 1.0 + 0.11 * math.cos(ang * 8.0 + seed) + 0.05 * math.sin(t * 22.0 + seed)
            r_in = ca * rad * 1.15 * flute
            r_up = sa * rad * 0.80 * flute
            # Sculpt 2 jagged bone serrations strictly along the INNER biting edge (ca > 0.45)!
            if ca > 0.45:
                serr = 0.0
                for tc, tw, th in [(0.36, 0.065, 0.062), (0.62, 0.055, 0.045)]:
                    serr += th * math.exp(-(((t - tc) / tw) ** 2))
                r_in += serr * ((ca - 0.45) / 0.55)
            ring.append(bm.verts.new(c + n_in * r_in + n_up * r_up))
        rings.append((t, ring))

    for ir in range(n_rings):
        t0, r0 = rings[ir]
        t1, r1 = rings[ir + 1]
        for isd in range(n_sides):
            is2 = (isd + 1) % n_sides
            f = bm.faces.new((r0[isd], r0[is2], r1[is2], r1[isd]))
            f.material_index = mat_bone_idx
            f.smooth = True
            u0, u1 = isd / n_sides, (isd + 1) / n_sides
            for lp, uv in zip(f.loops, [(u0, t0), (u1, t0), (u1, t1), (u0, t1)]):
                lp[uv_layer].uv = uv

    tip_v = bm.verts.new(p3 + bez_tan(1.0) * 0.025)
    _, r_last = rings[-1]
    for isd in range(n_sides):
        f = bm.faces.new((r_last[isd], r_last[(isd + 1) % n_sides], tip_v))
        f.material_index = mat_bone_idx
        f.smooth = True
        for lp in f.loops:
            lp[uv_layer].uv = (isd / n_sides, 1.0)


def _build_sculpted_shell(bm, uv_layer, y_samples, radius_fn, eye_sockets, mat_skin_idx,
                          n_rad=64, seed=1, hollow_front=False, hollow_back=False, mat_maw_idx=2,
                          annular_creases=None):
    """High-density organically sculpted worm carapace with deep annular creases & clean carved eye sockets."""
    rings = []
    n_y = len(y_samples)
    for iy, y in enumerate(y_samples):
        ty = iy / max(1, n_y - 1)
        r_base, z_off, flat_z = radius_fn(ty, y)

        crease_dip = 0.0
        if annular_creases:
            for cy, cw, cd in annular_creases:
                crease_dip -= cd * math.exp(-(((y - cy) / cw) ** 2))

        ring = []
        for ir in range(n_rad):
            ang = (ir / n_rad) * math.tau
            ca, sa = math.cos(ang), math.sin(ang)

            pt_base = Vector((ca * r_base, y, z_off + sa * r_base * flat_z))

            # Dampen rough noise right around every eye socket so eyelids sit cleanly proud & unburied!
            eye_damp = 1.0
            socket_push = 0.0
            push_dir = Vector((ca, 0.0, sa)).normalized()
            for ec, en, erad in eye_sockets:
                dist = (pt_base - ec).length
                if dist < erad * 1.85:
                    t_s = dist / max(1e-4, erad)
                    local_d = max(0.0, min(1.0, (t_s - 0.90) / 0.85))
                    eye_damp = min(eye_damp, local_d * local_d)
                    if t_s < 0.90:
                        socket_push -= erad * 0.25 * (1.0 - (t_s / 0.90) ** 2)
                        push_dir = en
                    elif t_s < 1.80:
                        brow = math.sin(((t_s - 0.90) / 0.90) * math.pi)
                        socket_push += erad * 0.12 * brow
                        push_dir = en

            n_big = fbm3(ca * 2.4 + seed * 1.7, y * 3.6 - seed, sa * 2.4 + seed * 0.9, octaves=3)
            n_med = fbm3(ca * 5.4 - seed, y * 7.0 + seed, sa * 5.4, octaves=2)
            rib = 0.028 * math.cos(ang * 8.0 + n_big * 1.4)
            front_damp = 1.0
            if hollow_front and ty > 0.84:
                front_damp = max(0.25, 1.0 - (ty - 0.84) / 0.18)

            disp = (0.090 * n_big + 0.036 * n_med + rib) * eye_damp * front_damp
            r_eff = max(0.02, r_base * (1.0 + disp + crease_dip * (0.45 + 0.55 * eye_damp)))
            pt = Vector((ca * r_eff, y, z_off + sa * r_eff * flat_z)) + push_dir * socket_push
            ring.append(bm.verts.new(pt))
        rings.append((ty, ring))

    for iy in range(n_y - 1):
        t0, r0 = rings[iy]
        t1, r1 = rings[iy + 1]
        for ir in range(n_rad):
            ir2 = (ir + 1) % n_rad
            f = bm.faces.new((r0[ir], r0[ir2], r1[ir2], r1[ir]))
            f.material_index = mat_skin_idx
            f.smooth = True
            for lp in f.loops:
                lp[uv_layer].uv = (ir / n_rad, t0)

    if hollow_front:
        _, r_prev = rings[-1]
        y_f = y_samples[-1]
        lip_steps = [
            (0.92,  0.045, -0.015, mat_skin_idx),
            (0.78,  0.056, -0.030, mat_skin_idx),
            (0.62,  0.015, -0.042, mat_skin_idx),
            (0.46, -0.140, -0.050, mat_maw_idx),
            (0.32, -0.380, -0.055, mat_maw_idx),
        ]
        prev_ring = r_prev
        for scale_r, dy, dz, m_idx in lip_steps:
            nxt = []
            for ir, v in enumerate(r_prev):
                ang = (ir / n_rad) * math.tau
                pleat = 1.0 + 0.038 * math.sin(ang * 8.0 + 0.5)
                nxt.append(bm.verts.new((
                    v.co.x * scale_r * pleat * 1.04,
                    y_f + dy,
                    (v.co.z - dz) * scale_r * pleat * 0.88 + dz,
                )))
            for ir in range(n_rad):
                ir2 = (ir + 1) % n_rad
                f = bm.faces.new((prev_ring[ir], prev_ring[ir2], nxt[ir2], nxt[ir]))
                f.material_index = m_idx
                f.smooth = True
            prev_ring = nxt

        v_throat = bm.verts.new((0.0, y_f - 0.62, -0.05))
        for ir in range(n_rad):
            f = bm.faces.new((prev_ring[ir], prev_ring[(ir + 1) % n_rad], v_throat))
            f.material_index = mat_maw_idx
            f.smooth = True
    else:
        _, r_front = rings[-1]
        v_fc = bm.verts.new((0.0, y_samples[-1] + 0.08, 0.0))
        for ir in range(n_rad):
            f = bm.faces.new((r_front[ir], r_front[(ir + 1) % n_rad], v_fc))
            f.material_index = mat_skin_idx
            f.smooth = True

    if hollow_back:
        _, r_back = rings[0]
        y_b = y_samples[0]
        r_bin = [bm.verts.new((v.co.x * 0.68, y_b + 0.08, v.co.z * 0.68)) for v in r_back]
        v_bc = bm.verts.new((0.0, y_b + 0.25, 0.0))
        for ir in range(n_rad):
            ir2 = (ir + 1) % n_rad
            f1 = bm.faces.new((r_back[ir2], r_back[ir], r_bin[ir], r_bin[ir2]))
            f1.material_index = mat_skin_idx
            f1.smooth = True
            f2 = bm.faces.new((r_bin[ir2], r_bin[ir], v_bc))
            f2.material_index = mat_maw_idx
            f2.smooth = True
    else:
        _, r_back = rings[0]
        v_bc = bm.verts.new((0.0, y_samples[0] - 0.04, 0.0))
        for ir in range(n_rad):
            f = bm.faces.new((r_back[(ir + 1) % n_rad], r_back[ir], v_bc))
            f.material_index = mat_skin_idx
            f.smooth = True


# ---------------------------------------------------------------------------
# 3. Build the 3 Master Modules: HEAD + BODY (5-Eye) + TAIL (3-Eye Symmetrical)
# ---------------------------------------------------------------------------
def build_eow_master_meshes(eye_awake_glow=0.22):
    mat_skin = make_eow_chitin_flesh_mat()
    mat_lid = make_eow_eyelid_rim_mat()
    mat_maw = make_eow_inner_maw_mat()
    mat_mandible = make_eow_bone_mandible_mat("EoW_BoneMandible_Mat", is_spine=False)
    mat_spine = make_eow_bone_mandible_mat("EoW_ChitinSpine_Mat", is_spine=True)
    mat_eye = make_eow_eyeball_mat(awake_glow=eye_awake_glow)
    mats = [mat_skin, mat_lid, mat_maw, mat_mandible, mat_eye, mat_spine]

    # === A. HEAD MASTER MESH (Exact Surface-Mounted Giant Forward Brow Eye + 2 Temple Eyes!) ===
    bm_h = bmesh.new()
    uv_h = bm_h.loops.layers.uv.new("UVMap")
    y_h_min, y_h_max = -0.68, 0.64
    y_h = [y_h_min + (y_h_max - y_h_min) * (i / 36.0) for i in range(37)]

    def head_radius_fn(ty, y):
        # Armored grub cranium sloping boldly downward over the brow so the giant eye faces forward-up!
        bulge = 0.50 + 0.145 * math.sin(ty * math.pi * 0.86) - 0.185 * (ty ** 2.1)
        z_off = 0.04 * math.sin(ty * math.pi) - 0.09 * (ty ** 2.2)
        return bulge, z_off, 0.90

    # EXACT surface-derived eye frames — ZERO buried eyeballs/eyelids!
    h_p0, h_n0 = surface_eye_frame(head_radius_fn, y_h_min, y_h_max, y=0.24, ang_deg=90.0, out_offset=0.012)
    # Tilt forehead eye slightly more forward so it glares straight down the snout (ref_01 top-left!)
    h_n0 = (h_n0 + Vector((0.0, 0.30, 0.0))).normalized()
    h_pL, h_nL = surface_eye_frame(head_radius_fn, y_h_min, y_h_max, y=-0.02, ang_deg=142.0, out_offset=0.015)
    h_nL = (h_nL + Vector((0.0, 0.24, 0.0))).normalized()
    h_pR, h_nR = surface_eye_frame(head_radius_fn, y_h_min, y_h_max, y=-0.02, ang_deg=38.0, out_offset=0.015)
    h_nR = (h_nR + Vector((0.0, 0.24, 0.0))).normalized()

    head_eyes = [
        (h_p0, h_n0, 0.220, 1),
        (h_pL, h_nL, 0.122, 2),
        (h_pR, h_nR, 0.122, 3),
    ]
    _build_sculpted_shell(
        bm_h, uv_h, y_h, head_radius_fn,
        eye_sockets=[(p, n, r) for p, n, r, _ in head_eyes],
        mat_skin_idx=0, n_rad=64, seed=11,
        hollow_front=True, hollow_back=True, mat_maw_idx=2,
        # 3 crisp sculpted armored head folds behind the eyes (exact ref_01 top-left!)
        annular_creases=[(-0.46, 0.055, 0.095), (-0.22, 0.055, 0.085)],
    )
    for ep, en, er, esd in head_eyes:
        _add_sunken_hooded_eye(bm_h, uv_h, ep, en, er, mat_skin_idx=0, mat_eyelid_idx=1, mat_eye_idx=4, seed=esd)

    # 4 curved dark-rooted inner bone fangs (tucked cleanly inside fleshy mouth, ZERO clip with mandible roots!)
    for side in (-1.0, 1.0):
        _add_curved_bone(
            bm_h, uv_h,
            base_pos=Vector((side * 0.11, 0.58, 0.03)),
            dir_fwd=Vector((side * 0.04, 0.86, -0.50)),
            curve_dir=Vector((-side * 0.35, -0.35, -0.86)),
            length=0.26, base_r=0.046, curve_amt=0.30, mat_bone_idx=3, seed=int(10 + side),
        )
        _add_curved_bone(
            bm_h, uv_h,
            base_pos=Vector((side * 0.10, 0.56, -0.19)),
            dir_fwd=Vector((side * 0.05, 0.90, 0.42)),
            curve_dir=Vector((-side * 0.38, -0.20, 0.90)),
            length=0.19, base_r=0.038, curve_amt=0.26, mat_bone_idx=3, seed=int(20 + side),
        )
        # Sculpted wrinkled fleshy jaw-socket collar wrapping tightly around Mandible_L/R root (QA P1 fix!)
        cuff_c = Vector((side * 0.26, 0.49, -0.11))
        cuff_dir = Vector((side * 0.24, 0.96, -0.05)).normalized()
        cuff_up = Vector((0.0, 0.0, 1.0))
        cuff_side = cuff_dir.cross(cuff_up).normalized()
        cuff_up = cuff_side.cross(cuff_dir).normalized()
        c_rings = []
        c_prof = [(-0.08, 0.205), (-0.01, 0.195), (0.06, 0.170), (0.11, 0.148), (0.08, 0.122)]
        for dy_c, rc in c_prof:
            ring = []
            for ia in range(20):
                ang = (ia / 20.0) * math.tau
                wrink = 1.0 + 0.07 * math.sin(ang * 7.0 + side)
                pt_c = cuff_c + cuff_dir * dy_c + (cuff_side * math.cos(ang) + cuff_up * math.sin(ang)) * (rc * wrink)
                ring.append(bm_h.verts.new(pt_c))
            c_rings.append(ring)
        for ir in range(len(c_rings) - 1):
            for ia in range(20):
                ia2 = (ia + 1) % 20
                fc = bm_h.faces.new((c_rings[ir][ia], c_rings[ir][ia2], c_rings[ir + 1][ia2], c_rings[ir + 1][ia]))
                fc.material_index = 0 if ir < 3 else 1
                fc.smooth = True

    # Backward-swept bilateral flank & rear-dorsal spines (100% clear of all 3 head eyes!)
    head_spines = [
        ( 0.24, 0.43, -0.14, 0.23, 0.060),
        (-0.04, 0.52, -0.12, 0.30, 0.076),
        (-0.32, 0.53, -0.10, 0.29, 0.072),
        (-0.54, 0.49, -0.08, 0.24, 0.064),
    ]
    for si, (sy, sr, sz, slen, sbr) in enumerate(head_spines):
        for side in (-1.0, 1.0):
            _add_curved_bone(
                bm_h, uv_h,
                base_pos=Vector((side * sr * 0.92, sy, sz)),
                dir_fwd=Vector((side * 0.84, -0.48, -0.22)),
                curve_dir=Vector((0.0, -0.88, -0.32)),
                length=slen, base_r=sbr, curve_amt=0.28, mat_bone_idx=5,
                n_rings=8, n_sides=9, seed=30 + si, add_flesh_cuff=True, mat_skin_idx=0,
            )
            if sy < -0.20:
                _add_curved_bone(
                    bm_h, uv_h,
                    base_pos=Vector((side * sr * 0.56, sy, 0.38)),
                    dir_fwd=Vector((side * 0.55, -0.58, 0.60)),
                    curve_dir=Vector((0.0, -0.90, 0.25)),
                    length=slen * 0.68, base_r=sbr * 0.72, curve_amt=0.24, mat_bone_idx=5,
                    n_rings=7, n_sides=8, seed=45 + si, add_flesh_cuff=True, mat_skin_idx=0,
                )

    bmesh.ops.recalc_face_normals(bm_h, faces=bm_h.faces)
    me_head = bpy.data.meshes.new("EoW_Head_Mesh")
    bm_h.to_mesh(me_head)
    bm_h.free()
    for m in mats:
        me_head.materials.append(m)

    # === A2. MASSIVE WIDE-SWEEPING STAG-BEETLE FLUTED BONE PINCER MANDIBLES ===
    mandible_meshes = {}
    for side, tag in [(-1.0, "L"), (1.0, "R")]:
        bm_m = bmesh.new()
        uv_m = bm_m.loops.layers.uv.new("UVMap")
        _add_stag_pincer_mandible(bm_m, uv_m, side, mat_bone_idx=0, seed=70 + int(side))
        bmesh.ops.recalc_face_normals(bm_m, faces=bm_m.faces)
        me_m = bpy.data.meshes.new(f"EoW_Mandible_{tag}_Mesh")
        bm_m.to_mesh(me_m)
        bm_m.free()
        me_m.materials.append(mat_mandible)
        mandible_meshes[tag] = me_m

    # === B. IDENTICAL REUSABLE BODY SEGMENT MASTER MESH (EoW_Body_Mesh — EXACT 5 EYES, TIGHT-BEND SAFE!) ===
    bm_b = bmesh.new()
    uv_b = bm_b.loops.layers.uv.new("UVMap")
    y_b_min, y_b_max = -0.51, 0.51
    y_b = [y_b_min + (y_b_max - y_b_min) * (i / 30.0) for i in range(31)]

    def body_radius_fn(ty, y):
        bulge = 0.41 + 0.21 * (math.sin(ty * math.pi) ** 0.65)
        return bulge, 0.0, 0.94

    # QA P1 FIX: Pull 4 corner shoulder eyes slightly inward along Y (±0.165 vs ±0.22) so adjacent segments
    # NEVER collide/clip eyeballs even on tight 30-deg mine tunnel S-curves!
    bp0, bn0 = surface_eye_frame(body_radius_fn, y_b_min, y_b_max, y=0.00, ang_deg=90.0, out_offset=0.010)
    bp1, bn1 = surface_eye_frame(body_radius_fn, y_b_min, y_b_max, y=0.165, ang_deg=134.0, out_offset=0.010)
    bp2, bn2 = surface_eye_frame(body_radius_fn, y_b_min, y_b_max, y=0.165, ang_deg=46.0, out_offset=0.010)
    bp3, bn3 = surface_eye_frame(body_radius_fn, y_b_min, y_b_max, y=-0.165, ang_deg=134.0, out_offset=0.010)
    bp4, bn4 = surface_eye_frame(body_radius_fn, y_b_min, y_b_max, y=-0.165, ang_deg=46.0, out_offset=0.010)

    body_eyes = [
        (bp0, bn0, 0.195, 101),
        (bp1, bn1, 0.110, 102),
        (bp2, bn2, 0.110, 103),
        (bp3, bn3, 0.110, 104),
        (bp4, bn4, 0.110, 105),
    ]
    _build_sculpted_shell(
        bm_b, uv_b, y_b, body_radius_fn,
        eye_sockets=[(p, n, r) for p, n, r, _ in body_eyes],
        mat_skin_idx=0, n_rad=56, seed=21,
        hollow_front=False, hollow_back=True, mat_maw_idx=2,
        annular_creases=[(-0.34, 0.055, 0.055), (0.34, 0.055, 0.055)],
    )
    for ep, en, er, esd in body_eyes:
        _add_sunken_hooded_eye(bm_b, uv_b, ep, en, er, mat_skin_idx=0, mat_eyelid_idx=1, mat_eye_idx=4, seed=esd)

    # Clean bilateral flank spine rows (100% below eye cluster)
    for side in (-1.0, 1.0):
        for sy, slen in [(0.16, 0.27), (-0.18, 0.26)]:
            _add_curved_bone(
                bm_b, uv_b,
                base_pos=Vector((side * 0.54, sy, 0.00)),
                dir_fwd=Vector((side * 0.90, -0.40, -0.14)),
                curve_dir=Vector((0.0, -0.88, -0.35)),
                length=slen, base_r=0.072, curve_amt=0.28, mat_bone_idx=5,
                n_rings=8, n_sides=9, seed=120, add_flesh_cuff=True, mat_skin_idx=0,
            )
        for sy, slen in [(0.15, 0.24), (-0.17, 0.23)]:
            _add_curved_bone(
                bm_b, uv_b,
                base_pos=Vector((side * 0.44, sy, -0.28)),
                dir_fwd=Vector((side * 0.78, -0.38, -0.48)),
                curve_dir=Vector((0.0, -0.85, -0.45)),
                length=slen, base_r=0.064, curve_amt=0.25, mat_bone_idx=5,
                n_rings=7, n_sides=8, seed=135, add_flesh_cuff=True, mat_skin_idx=0,
            )

    bmesh.ops.recalc_face_normals(bm_b, faces=bm_b.faces)
    me_body = bpy.data.meshes.new("EoW_Body_Mesh")
    bm_b.to_mesh(me_body)
    bm_b.free()
    for m in mats:
        me_body.materials.append(m)

    # === C. TAIL MASTER MESH (SYMMETRICAL 1+2 EYES + 3 TELESCOPING RINGS + SMOOTH FLUTED STINGER!) ===
    bm_t = bmesh.new()
    uv_t = bm_t.loops.layers.uv.new("UVMap")
    y_t_min, y_t_max = -0.98, 0.50
    y_t = [y_t_min + (y_t_max - y_t_min) * (i / 40.0) for i in range(41)]

    def tail_radius_fn(ty, y):
        base = 0.145 + 0.455 * (ty ** 0.72)
        if ty > 0.86:
            base *= (1.0 - 0.14 * ((ty - 0.86) / 0.14))
        return base, 0.0, 0.94

    tp0, tn0 = surface_eye_frame(tail_radius_fn, y_t_min, y_t_max, y=0.10, ang_deg=90.0, out_offset=0.010)
    tpL, tnL = surface_eye_frame(tail_radius_fn, y_t_min, y_t_max, y=-0.25, ang_deg=134.0, out_offset=0.012)
    tpR, tnR = surface_eye_frame(tail_radius_fn, y_t_min, y_t_max, y=-0.25, ang_deg=46.0, out_offset=0.012)

    tail_eyes = [
        (tp0, tn0, 0.190, 210),
        (tpL, tnL, 0.118, 211),
        (tpR, tnR, 0.118, 212),
    ]
    _build_sculpted_shell(
        bm_t, uv_t, y_t, tail_radius_fn,
        eye_sockets=[(p, n, r) for p, n, r, _ in tail_eyes],
        mat_skin_idx=0, n_rad=56, seed=31,
        hollow_front=False, hollow_back=False, mat_maw_idx=2,
        annular_creases=[(-0.74, 0.050, 0.095), (-0.48, 0.055, 0.085), (-0.10, 0.060, 0.060)],
    )
    for ep, en, er, esd in tail_eyes:
        _add_sunken_hooded_eye(bm_t, uv_t, ep, en, er, mat_skin_idx=0, mat_eyelid_idx=1, mat_eye_idx=4, seed=esd)

    _add_curved_bone(
        bm_t, uv_t,
        base_pos=Vector((0.0, -0.88, 0.0)),
        dir_fwd=Vector((0.0, -1.0, -0.04)),
        curve_dir=Vector((0.0, 0.0, 1.0)),
        length=0.72, base_r=0.168, curve_amt=0.05, mat_bone_idx=5,
        n_rings=16, n_sides=16, flute_amp=0.14, seed=201,
        add_flesh_cuff=True, mat_skin_idx=0, blade_xy=(0.95, 0.95),
    )

    tail_spines = [
        ( 0.16, 0.50, -0.06, 0.26, 0.066),
        (-0.14, 0.42, -0.06, 0.22, 0.058),
        (-0.44, 0.33, -0.05, 0.18, 0.048),
        (-0.68, 0.24, -0.04, 0.14, 0.040),
    ]
    for si, (sy, sr, sz, slen, sbr) in enumerate(tail_spines):
        for side in (-1.0, 1.0):
            _add_curved_bone(
                bm_t, uv_t,
                base_pos=Vector((side * sr, sy, sz)),
                dir_fwd=Vector((side * 0.84, -0.50, -0.18)),
                curve_dir=Vector((0.0, -0.88, -0.25)),
                length=slen, base_r=sbr, curve_amt=0.25, mat_bone_idx=5,
                n_rings=7, n_sides=8, seed=220 + si, add_flesh_cuff=True, mat_skin_idx=0,
            )

    bmesh.ops.recalc_face_normals(bm_t, faces=bm_t.faces)
    me_tail = bpy.data.meshes.new("EoW_Tail_Mesh")
    bm_t.to_mesh(me_tail)
    bm_t.free()
    for m in mats:
        me_tail.materials.append(m)

    return {
        "head_mesh": me_head,
        "mandible_L_mesh": mandible_meshes["L"],
        "mandible_R_mesh": mandible_meshes["R"],
        "body_mesh": me_body,
        "tail_mesh": me_tail,
        "materials": mats,
    }


def spawn_head_assembly(name, assets, col, location=(0, 0, 0), rotation=(0, 0, 0), scale=1.0, animate_jaw=False):
    head_obj = bpy.data.objects.new(name, assets["head_mesh"])
    head_obj.location = location
    head_obj.rotation_euler = rotation
    head_obj.scale = (scale, scale, scale)
    col.objects.link(head_obj)

    for side, tag in [(-1.0, "L"), (1.0, "R")]:
        m_obj = bpy.data.objects.new(f"{name}_Mandible_{tag}", assets[f"mandible_{tag}_mesh"])
        m_obj.parent = head_obj
        m_obj.location = (side * 0.26, 0.48, -0.11)
        m_obj.rotation_euler = (0.0, 0.0, 0.0)
        col.objects.link(m_obj)
        if animate_jaw:
            # EXACT sign: -side * deg opens jaws OUTWARD for +deg, clamps INWARD for -deg!
            for fr, deg in [(1, 2.0), (24, 16.0), (42, -5.0), (65, 14.0), (95, -4.0), (135, 16.0), (180, 2.0)]:
                m_obj.rotation_euler.z = math.radians(-side * deg)
                m_obj.keyframe_insert(data_path="rotation_euler", index=2, frame=fr)

    return head_obj


# ---------------------------------------------------------------------------
# 4. Full 72-Segment Spline Worm Spawner (1 Head + 70 Identical Body + 1 Tail!)
# ---------------------------------------------------------------------------
def build_coiling_3d_curve(name, col, pts, tilts_deg=None):
    cd = bpy.data.curves.new(f"{name}_Curve", type='CURVE')
    cd.dimensions = '3D'
    cd.resolution_u = 36
    cd.use_path = True
    cd.path_duration = 180

    spl = cd.splines.new('BEZIER')
    spl.bezier_points.add(len(pts) - 1)
    for i, p in enumerate(pts):
        bp = spl.bezier_points[i]
        bp.co = Vector(p)
        bp.handle_left_type = 'AUTO'
        bp.handle_right_type = 'AUTO'
        if tilts_deg and i < len(tilts_deg):
            bp.tilt = math.radians(tilts_deg[i])

    obj = bpy.data.objects.new(name, cd)
    col.objects.link(obj)
    return obj


def spawn_eow_worm_on_curve(name, curve_obj, assets, col, n_body=70, seg_scale=1.0,
                            seg_spacing=0.74, start_head_t=0.80, end_head_t=0.99,
                            frame_start=1, frame_end=180):
    deps = bpy.context.evaluated_depsgraph_get()
    eval_c = curve_obj.evaluated_get(deps)
    me_tmp = eval_c.to_mesh()
    verts = me_tmp.vertices
    curve_len = sum((verts[i + 1].co - verts[i].co).length for i in range(len(verts) - 1))
    eval_c.to_mesh_clear()
    curve_len = max(1.0, curve_len)

    dt_per_seg = (seg_spacing * seg_scale) / curve_len
    total_segs = n_body + 2

    worm_root = bpy.data.objects.new(f"{name}_Root", None)
    worm_root.empty_display_size = 0.5
    col.objects.link(worm_root)

    objs = []
    for idx in range(total_segs):
        if idx == 0:
            seg = spawn_head_assembly(f"{name}_00_Head", assets, col, scale=seg_scale, animate_jaw=True)
        elif idx == total_segs - 1:
            seg = bpy.data.objects.new(f"{name}_{idx:02d}_Tail", assets["tail_mesh"])
            seg.scale = (seg_scale, seg_scale, seg_scale)
            col.objects.link(seg)
        else:
            seg = bpy.data.objects.new(f"{name}_{idx:02d}_Body", assets["body_mesh"])
            seg.scale = (seg_scale, seg_scale, seg_scale)
            col.objects.link(seg)

        seg.parent = worm_root
        seg.location = (0.0, 0.0, 0.0)
        seg.rotation_euler = (0.0, 0.0, 0.0)

        con = seg.constraints.new('FOLLOW_PATH')
        con.name = "Slither_Path"
        con.target = curve_obj
        con.use_fixed_location = True
        con.use_curve_follow = True
        con.forward_axis = 'FORWARD_Y'
        con.up_axis = 'UP_Z'

        t0 = max(0.0, min(1.0, start_head_t - idx * dt_per_seg))
        t1 = max(0.0, min(1.0, end_head_t - idx * dt_per_seg))

        con.offset_factor = t0
        con.keyframe_insert(data_path="offset_factor", frame=frame_start)
        con.offset_factor = t1
        con.keyframe_insert(data_path="offset_factor", frame=frame_end)

        if seg.animation_data and seg.animation_data.action:
            act = seg.animation_data.action
            if hasattr(act, "layers") and len(act.layers) > 0 and len(act.slots) > 0:
                cb = act.layers[0].strips[0].channelbag(act.slots[0])
                if cb:
                    for fc in cb.fcurves:
                        for kp in fc.keyframe_points:
                            kp.interpolation = 'LINEAR'
        objs.append(seg)

    print(f"  [EOW WORM] Built '{name}': 1 Head + {n_body} Identical Body + 1 Tail = {total_segs} segs ({1*3 + n_body*5 + 1*3} eyeballs!) on {curve_len:.1f}m spline")
    return worm_root, objs


# ---------------------------------------------------------------------------
# 5. Standalone Showcase Scene (`eow_showcase.blend`) + Verification Renders
# ---------------------------------------------------------------------------
def build_showcase_studio(scene, col_stage):
    world = bpy.data.worlds.new("EoW_StudioWorld")
    scene.world = world
    bg = next((n for n in world.node_tree.nodes if n.type == 'BACKGROUND'), None)
    if bg:
        bg.inputs[0].default_value = hex_rgba("#13161C")
        bg.inputs[1].default_value = 0.50

    bpy.ops.mesh.primitive_plane_add(size=120.0, location=(0.0, 5.0, 0.0))
    fl = bpy.context.active_object
    fl.name = "Studio_Floor"
    fmat = bpy.data.materials.new("Studio_DarkSlateFloor_Mat")
    bsdf = next((n for n in fmat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)
    bsdf.inputs["Base Color"].default_value = hex_rgba("#171A20")
    bsdf.inputs["Roughness"].default_value = 0.88
    bsdf.inputs["Specular IOR Level"].default_value = 0.12
    fl.data.materials.append(fmat)
    for c in list(fl.users_collection):
        c.objects.unlink(fl)
    col_stage.objects.link(fl)

    def add_light(name, ltype, loc, rot_deg, energy, size=4.0, color=(1, 1, 1)):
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

    # Bay 1 (Y = -14m): Soft DISK studio lights matching ref_01 turnaround (ZERO square mirror blobs!)
    add_light("Mod_Key_Left", 'AREA', (-3.8, -19.2, 5.4), (48, 0, -34), 1950.0, size=5.5, color=(0.98, 0.96, 1.0))
    add_light("Mod_Fill_Right", 'AREA', (5.5, -18.0, 3.2), (62, 0, 46), 460.0, size=7.0, color=(0.76, 0.84, 0.98))
    add_light("Mod_Rim_Back", 'AREA', (0.0, -7.8, 4.4), (56, 0, 180), 1500.0, size=7.0, color=(1.0, 0.92, 0.84))

    # Bay 2 (Y = +8m..+28m): Dramatic Boss Stage Lighting for 72-Segment Coiling Worm
    add_light("Boss_Key_Main", 'AREA', (9.5, 2.0, 9.0), (48, 0, 42), 7200.0, size=8.5, color=(0.95, 0.96, 1.0))
    add_light("Boss_Fill_Cool", 'AREA', (-10.0, 5.0, 5.5), (60, 0, -48), 2100.0, size=10.0, color=(0.74, 0.80, 0.98))
    add_light("Boss_Rim_Back", 'AREA', (-1.0, 29.0, 7.5), (56, 0, 180), 6200.0, size=10.5, color=(1.0, 0.90, 0.80))

    # 1.75m yellow reference scale pillar (Lao Zhou height!)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(-4.2, -14.0, 0.875))
    post = bpy.context.active_object
    post.name = "ScaleRef_175cm_HumanHeight"
    post.scale = (0.08, 0.08, 1.75)
    bpy.ops.object.transform_apply(scale=True)
    pmat = bpy.data.materials.new("ScaleRef_Yellow")
    next(n for n in pmat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED').inputs["Base Color"].default_value = (0.85, 0.62, 0.04, 1.0)
    post.data.materials.append(pmat)
    for c in list(post.users_collection):
        c.objects.unlink(post)
    col_stage.objects.link(post)

    def add_cam(name, loc, tgt, lens=42.0):
        cd = bpy.data.cameras.new(name)
        cd.lens = lens
        co = bpy.data.objects.new(name, cd)
        col_stage.objects.link(co)
        co.location = loc
        co.rotation_euler = (Vector(tgt) - co.location).to_track_quat('-Z', 'Y').to_euler()
        return co

    cams = [
        add_cam("Cam_01_Modules_AnatomySheet", (0.10, -19.8, 3.85), (0.10, -14.0, 0.60), lens=38.0),
        add_cam("Cam_02_Head_Mandibles_CloseUp", (-1.05, -16.95, 2.15), (-2.35, -13.95, 0.62), lens=46.0),
        add_cam("Cam_03_Body5Eyes_And_Tail", (2.15, -16.85, 2.40), (1.30, -14.0, 0.58), lens=44.0),
        add_cam("Cam_04_Full72_Coiling_Boss", (8.8, 1.0, 4.6), (0.2, 14.5, 1.65), lens=30.0),
    ]
    scene.camera = cams[0]
    return cams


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


def main():
    bpy.ops.wm.read_factory_settings(use_empty=False)
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for c in list(bpy.data.collections):
        bpy.data.collections.remove(c)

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

    col_mods = bpy.data.collections.new("01_EoW_3_Master_Modules")
    col_worm = bpy.data.collections.new("02_EoW_Full_72Seg_Coiling_Boss")
    col_stage = bpy.data.collections.new("03_Studio_Stage_And_Cameras")
    for c in (col_mods, col_worm, col_stage):
        scene.collection.children.link(c)

    print("[1/4] Sculpting V3.5 Eater of Worlds 3 Master Modules (Head + 5-Eye Body + 3-Eye Tail)...")
    assets = build_eow_master_meshes(eye_awake_glow=0.22)

    # --- Bay 1 (Y = -14.0m): Anatomy Inspection Deck strictly matching ref_01 angles! ---
    spawn_head_assembly(
        "Demo_01_Head", assets, col_mods,
        location=(-2.35, -14.0, 0.64),
        rotation=(0.0, 0.0, math.radians(-140.0)),
        scale=1.0, animate_jaw=True,
    )
    for bi in range(3):
        b_obj = bpy.data.objects.new(f"Demo_02_Body_Seg{bi+1}", assets["body_mesh"])
        b_obj.location = (0.15 + (bi - 1) * 0.78, -14.0, 0.68)
        b_obj.rotation_euler = (math.radians(26.0), 0.0, math.radians(-90.0))
        col_mods.objects.link(b_obj)
    t_obj = bpy.data.objects.new("Demo_03_Tail", assets["tail_mesh"])
    t_obj.location = (2.68, -14.0, 0.64)
    t_obj.rotation_euler = (math.radians(16.0), 0.0, math.radians(-38.0))
    col_mods.objects.link(t_obj)

    # --- Bay 2 (Y = +6m..+28m): FULL 72-SEGMENT REARING COILING BOSS (Elevated cleanly >=0.74m above floor!) ---
    print("[2/4] Spawning FULL 72-Segment Animated Coiling Eater of Worlds along 3D Cobra-Strike S-Curve...")
    coil_pts = [
        (-13.5, 26.0, 0.74),
        ( -5.2, 30.2, 0.76),
        (  5.8, 28.6, 1.00),
        ( 12.0, 22.8, 0.76),
        (  6.5, 17.8, 1.55),
        ( -4.8, 19.2, 2.15),
        (-10.8, 14.8, 0.92),
        ( -5.5, 10.2, 0.78),
        (  0.6, 10.6, 1.42),
        (  4.6, 11.4, 2.42),
        (  5.6,  8.8, 2.82),
        (  4.6,  5.8, 2.38),
        (  3.2,  2.8, 1.82),
    ]
    coil_tilts = [0, 8, -10, 12, -14, 12, -10, 10, -6, 0, 0, 0, 0]
    curve_obj = build_coiling_3d_curve("EoW_72Seg_SlitherPath", col_worm, coil_pts, coil_tilts)
    spawn_eow_worm_on_curve(
        "EoW_Boss72", curve_obj, assets, col_worm,
        n_body=70, seg_scale=1.0, seg_spacing=0.79,
        start_head_t=0.83, end_head_t=0.98,
        frame_start=1, frame_end=180,
    )

    print("[3/4] Setting up studio lighting, cameras & saving eow_showcase.blend...")
    cams = build_showcase_studio(scene, col_stage)
    configure_ui(scene)
    scene.frame_set(65)

    bpy.ops.wm.save_as_mainfile(filepath=OUT_SHOWCASE_BLEND)
    print(f"[SAVED SHOWCASE BLEND] {OUT_SHOWCASE_BLEND}")

    print("[4/4] Rendering 4 V3.5 verification angles...")
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 720
    for i, cam in enumerate(cams, start=1):
        scene.camera = cam
        out_p = os.path.join(SCRATCH_DIR, f"eow_view_{i:02d}_{cam.name}.png")
        scene.render.filepath = out_p
        bpy.ops.render.render(write_still=True)
        print(f"  Rendered: {out_p}")

    scene.camera = cams[0]
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1080
    scene.frame_set(1)
    bpy.ops.wm.save_as_mainfile(filepath=OUT_SHOWCASE_BLEND)
    print("\nEATER OF WORLDS V3.5 MODELING COMPLETE!")


if __name__ == "__main__":
    main()
