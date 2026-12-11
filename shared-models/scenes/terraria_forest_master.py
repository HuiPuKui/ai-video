"""
Terraria Analog Horror Archive #01 (V2.0) — Shared Master Pacific Northwest Forest + Shot S02/S04a Lookdev
Cross-platform Blender 5.3+ / Cycles GPU (Windows RTX OptiX/CUDA + macOS Metal auto-detect)

Strictly aligned to locked visual refs:
  - storyboard_refs/ref_01_s02_wooden_bridge_foreshadow.jpg
  - storyboard_refs/ref_02_s04a_fake_moon_flashlight_glint.jpg
  - storyboard_refs/ref_03_s04b_eoc_phase1_reveal.jpg
  - storyboard_refs/official_sprites/eoc_p1.png

Builds reusable master scene (`master_forest_v2.blend`) shared across S01–S08:
  1. High-res wet muddy gravel road + mirror rainwater puddles + CC0 2K PBR forest floor (dark PNW humus)
  2. Real photogrammetry CC0 Douglas-fir forest (`fir_tree_01_b/c` hardware-instanced) + low-sunk evergreen
     understory saplings filling background depth behind the bridge + CC0 ferns, grass, mossy rocks, dark roadside twigs
  3. Hero 140-meter elevated wooden platform skybridge (dynamic diagonal framing, weathered dark-brown planks,
     X-braced timber trestles, knee braces, guardrails, bold unlit wooden torches every 2.0m)
  4. Weathered log Ranger Cabin tucked deep in right pines (subtle warm amber mullioned window + hinged door)
     & Watchtower floodlight pole placed behind bridge so power wire never slices through the S02a archway
  5. Enlarged homogeneous volumetric mist domain (Z in [-12, +96], tuned anisotropy=0.22 for crisp outgoing
     volumetric flashlight shafts!) + camera-aligned drifting night cloud veil layers across the moon face
  6. Upgraded V2 Eye of Cthulhu Phase 1 (`EoC_Phase1`): custom 2K procedural branching vascular capillary maps
     (replaces Voronoi marble cracks!) + subtle peeking lower tendrils + `LUNAR_DISGUISE` shader driver
  7. Renders 3 lookdev stills for verification:
       - `s02a_bridge_raw.png`: S02a Wooden Skybridge Foreshadowing (ref_01 target)
       - `s02b_moon_disguised_raw.png`: S02b Pure Supermoon Disguise (`LUNAR_DISGUISE=1.0`)
       - `s02b_moon_raw.png`: S04a / 16:9 Cover Flashlight Wet Specular Glint Reveal (ref_02 target)
"""

import glob
import math
import os
import random
import struct
import time
import zlib
import bpy
import bmesh
import numpy as np
from mathutils import Vector, Euler, Matrix

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
EP_DIR = os.path.dirname(SCRIPT_DIR)
ASSET_DIR = os.path.join(EP_DIR, "assets")
TEX_DIR = os.path.join(ASSET_DIR, "textures")
MOD_DIR = os.path.join(ASSET_DIR, "models")
EOC_TEX_DIR = os.path.join(TEX_DIR, "eoc_custom")
S02_DIR = os.path.join(EP_DIR, "shots", "s02_lookdev")
MASTER_BLEND = os.path.join(EP_DIR, "master_forest_v2.blend")
os.makedirs(S02_DIR, exist_ok=True)
os.makedirs(EOC_TEX_DIR, exist_ok=True)


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def ensure_col(name, parent=None):
    if name in bpy.data.collections:
        return bpy.data.collections[name]
    col = bpy.data.collections.new(name)
    if parent is None:
        bpy.context.scene.collection.children.link(col)
    else:
        parent.children.link(col)
    return col


def link_obj(obj, col):
    if obj.name not in col.objects:
        col.objects.link(obj)
    return obj


def set_smooth(obj, smooth=True):
    if obj.type == 'MESH' and obj.data.polygons:
        obj.data.polygons.foreach_set('use_smooth', [smooth] * len(obj.data.polygons))
        obj.data.update()


def hex_rgba(h, a=1.0):
    s = h.lstrip('#')
    r, g, b = int(s[0:2], 16) / 255.0, int(s[2:4], 16) / 255.0, int(s[4:6], 16) / 255.0
    lin = lambda c: c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return (lin(r), lin(g), lin(b), a)


def configure_cycles_gpu(scene, width=1920, height=1080, samples=72):
    """Auto-detect fastest Cycles GPU backend (Windows RTX OptiX -> CUDA -> HIP -> ONEAPI -> macOS Metal -> CPU)."""
    scene.render.engine = 'CYCLES'
    scene.render.resolution_x = width
    scene.render.resolution_y = height
    scene.render.resolution_percentage = 100
    scene.render.fps = 30
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGB'
    scene.render.image_settings.color_depth = '8'

    prefs = bpy.context.preferences.addons.get('cycles')
    use_gpu = False
    active_backend = 'CPU'
    active_devs = []

    if prefs is not None:
        cprefs = prefs.preferences
        for backend in ('OPTIX', 'CUDA', 'HIP', 'ONEAPI', 'METAL'):
            try:
                cprefs.compute_device_type = backend
                cprefs.get_devices()
                matched = [d for d in cprefs.devices if d.type == backend]
                if matched:
                    for dev in cprefs.devices:
                        dev.use = (dev.type == backend)
                    active_backend = backend
                    active_devs = [d.name for d in matched]
                    use_gpu = True
                    break
            except Exception:
                continue

    scene.cycles.device = 'GPU' if use_gpu else 'CPU'
    print(f"[RENDER] Cycles device={scene.cycles.device} backend={active_backend} devs={active_devs} samples={samples}")

    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.025
    scene.cycles.use_denoising = True
    try:
        scene.cycles.denoiser = 'OPENIMAGEDENOISE'
        scene.cycles.denoising_input_passes = 'RGB_ALBEDO_NORMAL'
        if hasattr(scene.cycles, 'denoising_use_gpu'):
            scene.cycles.denoising_use_gpu = use_gpu
    except Exception:
        pass

    scene.cycles.max_bounces = 6
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 3
    scene.cycles.transmission_bounces = 4
    scene.cycles.volume_bounces = 0
    scene.cycles.transparent_max_bounces = 12  # High for layered pine needles + dual drifting cloud veils
    scene.cycles.sample_clamp_direct = 16.0
    scene.cycles.sample_clamp_indirect = 5.0
    scene.cycles.volume_step_rate = 2.5
    scene.cycles.volume_max_steps = 64

    vt_items = [i.identifier for i in scene.view_settings.bl_rna.properties['view_transform'].enum_items]
    for pref in ('AgX', 'Filmic', 'Standard'):
        if pref in vt_items:
            scene.view_settings.view_transform = pref
            break
    look_items = [i.identifier for i in scene.view_settings.bl_rna.properties['look'].enum_items]
    for pref in ('AgX - Medium High Contrast', 'AgX - Punchy', 'Medium High Contrast', 'None'):
        if pref in look_items:
            scene.view_settings.look = pref
            break
    scene.view_settings.exposure = 0.34

    # Subtle bloom glare
    ng = bpy.data.node_groups.new('PNWHorrorComp', 'CompositorNodeTree')
    ng.interface.new_socket(name='Image', in_out='OUTPUT', socket_type='NodeSocketColor')
    scene.compositing_node_group = ng
    rl = ng.nodes.new('CompositorNodeRLayers')
    gl = ng.nodes.new('CompositorNodeGlare')
    gl.inputs['Type'].default_value = 'Bloom'
    gl.inputs['Threshold'].default_value = 1.05
    gl.inputs['Strength'].default_value = 0.24
    if 'Size' in gl.inputs:
        gl.inputs['Size'].default_value = 0.70
    out = ng.nodes.new('NodeGroupOutput')
    ng.links.new(rl.outputs['Image'], gl.inputs['Image'])
    ng.links.new(gl.outputs['Image'], out.inputs['Image'])


# ==============================================================================
# CC0 2K PBR TEXTURE MATERIAL BUILDER
# ==============================================================================

def load_img(path, colorspace='sRGB'):
    img = bpy.data.images.load(path, check_existing=True)
    try:
        img.colorspace_settings.name = colorspace
    except Exception:
        pass
    return img


def find_tex_map(tex_id, key):
    matches = glob.glob(os.path.join(TEX_DIR, tex_id, f"{key}.*"))
    return matches[0] if matches else None


def make_cc0_pbr_mat(name, tex_id, scale=(1.0, 1.0, 1.0), mapping_mode='BOX',
                     rough_mult=1.0, color_mult=(1.0, 1.0, 1.0), normal_strength=1.0,
                     metallic=0.0, coat=0.0, coat_rough=0.12):
    """Build true photorealistic PBR material from downloaded Poly Haven 2K maps."""
    mat = bpy.data.materials.new(name)
    nt = mat.node_tree
    bsdf = nt.nodes.get('Principled BSDF')
    bsdf.inputs['Metallic'].default_value = metallic
    if 'Coat Weight' in bsdf.inputs and coat > 0:
        bsdf.inputs['Coat Weight'].default_value = coat
        bsdf.inputs['Coat Roughness'].default_value = coat_rough

    tc = nt.nodes.new('ShaderNodeTexCoord')
    mp = nt.nodes.new('ShaderNodeMapping')
    mp.inputs['Scale'].default_value = scale
    src_out = tc.outputs['UV'] if mapping_mode == 'UV' else tc.outputs['Object']
    nt.links.new(src_out, mp.inputs['Vector'])

    proj = 'FLAT' if mapping_mode == 'UV' else 'BOX'

    diff_path = find_tex_map(tex_id, 'Diffuse')
    if diff_path:
        t_diff = nt.nodes.new('ShaderNodeTexImage')
        t_diff.image = load_img(diff_path, 'sRGB')
        t_diff.projection = proj
        if proj == 'BOX':
            t_diff.projection_blend = 0.2
        nt.links.new(mp.outputs['Vector'], t_diff.inputs['Vector'])
        if color_mult != (1.0, 1.0, 1.0):
            mix_c = nt.nodes.new('ShaderNodeMix')
            mix_c.data_type = 'RGBA'
            mix_c.blend_type = 'MULTIPLY'
            mix_c.inputs['Factor'].default_value = 1.0
            nt.links.new(t_diff.outputs['Color'], mix_c.inputs[6])
            mix_c.inputs[7].default_value = (*color_mult, 1.0)
            nt.links.new(mix_c.outputs[2], bsdf.inputs['Base Color'])
        else:
            nt.links.new(t_diff.outputs['Color'], bsdf.inputs['Base Color'])

    rough_path = find_tex_map(tex_id, 'Rough')
    if rough_path:
        t_r = nt.nodes.new('ShaderNodeTexImage')
        t_r.image = load_img(rough_path, 'Non-Color')
        t_r.projection = proj
        if proj == 'BOX':
            t_r.projection_blend = 0.2
        nt.links.new(mp.outputs['Vector'], t_r.inputs['Vector'])
        if abs(rough_mult - 1.0) > 0.01:
            mul = nt.nodes.new('ShaderNodeMath')
            mul.operation = 'MULTIPLY'
            mul.use_clamp = True
            mul.inputs[1].default_value = rough_mult
            nt.links.new(t_r.outputs['Color'], mul.inputs[0])
            nt.links.new(mul.outputs['Value'], bsdf.inputs['Roughness'])
        else:
            nt.links.new(t_r.outputs['Color'], bsdf.inputs['Roughness'])

    nor_path = find_tex_map(tex_id, 'nor_gl')
    if nor_path:
        t_n = nt.nodes.new('ShaderNodeTexImage')
        t_n.image = load_img(nor_path, 'Non-Color')
        t_n.projection = proj
        if proj == 'BOX':
            t_n.projection_blend = 0.2
        nt.links.new(mp.outputs['Vector'], t_n.inputs['Vector'])
        nmap = nt.nodes.new('ShaderNodeNormalMap')
        nmap.inputs['Strength'].default_value = normal_strength
        nt.links.new(t_n.outputs['Color'], nmap.inputs['Color'])
        nt.links.new(nmap.outputs['Normal'], bsdf.inputs['Normal'])

    return mat


def make_wet_forest_terrain_mat():
    """
    Blends two real 2K CC0 textures across the terrain:
      - Road (RoadMask=1.0): `brown_mud_rocks_01` (wet dark gravel + muddy wheel ruts + mirror puddles)
      - Forest floor (RoadMask=0.0): `forest_ground_04` (deep dark wet PNW pine needles & humus so distant ground
        NEVER looks like a pale grey snow slope!)
    """
    mat = bpy.data.materials.new('PNW_ForestTerrain_Blended')
    nt = mat.node_tree
    bsdf = nt.nodes.get('Principled BSDF')

    tc = nt.nodes.new('ShaderNodeTexCoord')
    mp_road = nt.nodes.new('ShaderNodeMapping')
    mp_road.inputs['Scale'].default_value = (0.40, 0.40, 0.40)
    nt.links.new(tc.outputs['Object'], mp_road.inputs['Vector'])

    mp_floor = nt.nodes.new('ShaderNodeMapping')
    mp_floor.inputs['Scale'].default_value = (0.28, 0.28, 0.28)
    nt.links.new(tc.outputs['Object'], mp_floor.inputs['Vector'])

    attr_road = nt.nodes.new('ShaderNodeAttribute')
    attr_road.attribute_name = 'RoadMask'
    attr_puddle = nt.nodes.new('ShaderNodeAttribute')
    attr_puddle.attribute_name = 'PuddleMask'

    def tex_node(tex_id, key, colorspace, mapping):
        t = nt.nodes.new('ShaderNodeTexImage')
        p = find_tex_map(tex_id, key)
        if p:
            t.image = load_img(p, colorspace)
        t.projection = 'FLAT'
        nt.links.new(mapping.outputs['Vector'], t.inputs['Vector'])
        return t

    r_diff = tex_node('brown_mud_rocks_01', 'Diffuse', 'sRGB', mp_road)
    r_rough = tex_node('brown_mud_rocks_01', 'Rough', 'Non-Color', mp_road)
    r_nor = tex_node('brown_mud_rocks_01', 'nor_gl', 'Non-Color', mp_road)

    f_diff = tex_node('forest_ground_04', 'Diffuse', 'sRGB', mp_floor)
    f_rough = tex_node('forest_ground_04', 'Rough', 'Non-Color', mp_floor)
    f_nor = tex_node('forest_ground_04', 'nor_gl', 'Non-Color', mp_floor)

    # Darken forest humus significantly more than gravel trail so road leads cleanly into dark woods
    f_dark = nt.nodes.new('ShaderNodeMix')
    f_dark.data_type = 'RGBA'
    f_dark.blend_type = 'MULTIPLY'
    f_dark.inputs['Factor'].default_value = 1.0
    nt.links.new(f_diff.outputs['Color'], f_dark.inputs[6])
    f_dark.inputs[7].default_value = (0.075, 0.095, 0.085, 1.0)

    r_dark = nt.nodes.new('ShaderNodeMix')
    r_dark.data_type = 'RGBA'
    r_dark.blend_type = 'MULTIPLY'
    r_dark.inputs['Factor'].default_value = 1.0
    nt.links.new(r_diff.outputs['Color'], r_dark.inputs[6])
    r_dark.inputs[7].default_value = (0.20, 0.19, 0.17, 1.0)

    mix_col = nt.nodes.new('ShaderNodeMix')
    mix_col.data_type = 'RGBA'
    nt.links.new(attr_road.outputs['Fac'], mix_col.inputs['Factor'])
    nt.links.new(f_dark.outputs[2], mix_col.inputs[6])
    nt.links.new(r_dark.outputs[2], mix_col.inputs[7])

    puddle_dark = nt.nodes.new('ShaderNodeMix')
    puddle_dark.data_type = 'RGBA'
    nt.links.new(attr_puddle.outputs['Fac'], puddle_dark.inputs['Factor'])
    nt.links.new(mix_col.outputs[2], puddle_dark.inputs[6])
    puddle_dark.inputs[7].default_value = (0.012, 0.018, 0.022, 1.0)
    nt.links.new(puddle_dark.outputs[2], bsdf.inputs['Base Color'])

    # Roughness: wet mud/gravel -> true mirror rainwater puddles (0.008)
    mix_r = nt.nodes.new('ShaderNodeMix')
    mix_r.data_type = 'FLOAT'
    nt.links.new(attr_road.outputs['Fac'], mix_r.inputs['Factor'])
    nt.links.new(f_rough.outputs['Color'], mix_r.inputs[2])
    nt.links.new(r_rough.outputs['Color'], mix_r.inputs[3])

    wet_r = nt.nodes.new('ShaderNodeMath')
    wet_r.operation = 'MULTIPLY'
    wet_r.inputs[1].default_value = 0.50
    nt.links.new(mix_r.outputs[0], wet_r.inputs[0])

    puddle_r = nt.nodes.new('ShaderNodeMix')
    puddle_r.data_type = 'FLOAT'
    nt.links.new(attr_puddle.outputs['Fac'], puddle_r.inputs['Factor'])
    nt.links.new(wet_r.outputs['Value'], puddle_r.inputs[2])
    puddle_r.inputs[3].default_value = 0.008
    nt.links.new(puddle_r.outputs[0], bsdf.inputs['Roughness'])

    if 'Coat Weight' in bsdf.inputs:
        nt.links.new(attr_puddle.outputs['Fac'], bsdf.inputs['Coat Weight'])
        bsdf.inputs['Coat Roughness'].default_value = 0.008
    if 'Specular IOR Level' in bsdf.inputs:
        spec_mix = nt.nodes.new('ShaderNodeMix')
        spec_mix.data_type = 'FLOAT'
        nt.links.new(attr_puddle.outputs['Fac'], spec_mix.inputs['Factor'])
        spec_mix.inputs[2].default_value = 0.48
        spec_mix.inputs[3].default_value = 0.85
        nt.links.new(spec_mix.outputs[0], bsdf.inputs['Specular IOR Level'])

    # Blend Normals & flatten completely inside standing rainwater puddles
    mix_n = nt.nodes.new('ShaderNodeMix')
    mix_n.data_type = 'RGBA'
    nt.links.new(attr_road.outputs['Fac'], mix_n.inputs['Factor'])
    nt.links.new(f_nor.outputs['Color'], mix_n.inputs[6])
    nt.links.new(r_nor.outputs['Color'], mix_n.inputs[7])

    flat_n = nt.nodes.new('ShaderNodeMix')
    flat_n.data_type = 'RGBA'
    nt.links.new(attr_puddle.outputs['Fac'], flat_n.inputs['Factor'])
    nt.links.new(mix_n.outputs[2], flat_n.inputs[6])
    flat_n.inputs[7].default_value = (0.5, 0.5, 1.0, 1.0)

    nmap = nt.nodes.new('ShaderNodeNormalMap')
    nmap.inputs['Strength'].default_value = 1.65
    nt.links.new(flat_n.outputs[2], nmap.inputs['Color'])
    nt.links.new(nmap.outputs['Normal'], bsdf.inputs['Normal'])
    return mat


def make_emissive_mat(name, color='#ff9e3f', strength=12.0):
    mat = bpy.data.materials.new(name)
    bsdf = mat.node_tree.nodes.get('Principled BSDF')
    bsdf.inputs['Base Color'].default_value = hex_rgba(color)
    bsdf.inputs['Emission Color'].default_value = hex_rgba(color)
    bsdf.inputs['Emission Strength'].default_value = strength
    return mat


def make_night_world(scene):
    world = bpy.data.worlds.new('PNW_NightWorld')
    scene.world = world
    nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputWorld')
    bg = nt.nodes.new('ShaderNodeBackground')

    tc = nt.nodes.new('ShaderNodeTexCoord')
    sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    noise = nt.nodes.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value = 5.0
    noise.inputs['Detail'].default_value = 10.0
    noise.inputs['Roughness'].default_value = 0.68

    ramp_sky = nt.nodes.new('ShaderNodeValToRGB')
    ramp_sky.color_ramp.elements[0].position = 0.0
    ramp_sky.color_ramp.elements[0].color = hex_rgba('#0d1a22')
    ramp_sky.color_ramp.elements[1].position = 0.48
    ramp_sky.color_ramp.elements[1].color = hex_rgba('#040a0f')

    ramp_cloud = nt.nodes.new('ShaderNodeValToRGB')
    ramp_cloud.color_ramp.elements[0].position = 0.44
    ramp_cloud.color_ramp.elements[0].color = hex_rgba('#000000')
    ramp_cloud.color_ramp.elements[1].position = 0.78
    ramp_cloud.color_ramp.elements[1].color = hex_rgba('#1b303d')

    mix = nt.nodes.new('ShaderNodeMix')
    mix.data_type = 'RGBA'
    mix.blend_type = 'ADD'
    mix.inputs['Factor'].default_value = 0.68

    nt.links.new(tc.outputs['Generated'], sep.inputs['Vector'])
    nt.links.new(sep.outputs['Z'], ramp_sky.inputs['Fac'])
    nt.links.new(tc.outputs['Generated'], noise.inputs['Vector'])
    nt.links.new(noise.outputs['Fac'], ramp_cloud.inputs['Fac'])
    nt.links.new(ramp_sky.outputs['Color'], mix.inputs[6])
    nt.links.new(ramp_cloud.outputs['Color'], mix.inputs[7])
    nt.links.new(mix.outputs[2], bg.inputs['Color'])
    bg.inputs['Strength'].default_value = 0.52
    nt.links.new(bg.outputs['Background'], out.inputs['Surface'])


def make_fog_material(density=0.0175, anisotropy=0.22):
    """
    Homogeneous volumetric mist.
    CRITICAL PHYSICS FIX: Anisotropy = 0.22 (instead of 0.66) preserves strong volumetric backscatter
    for outgoing off-camera flashlights, producing dramatic crisp Tyndall cones (ref_01 & ref_02)
    without blowing out surfaces into hard circular stage spotlights!
    """
    mat = bpy.data.materials.new('PNW_ValleyMist')
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    vol = nt.nodes.new('ShaderNodeVolumeScatter')
    vol.inputs['Color'].default_value = hex_rgba('#7596a8')
    vol.inputs['Density'].default_value = density
    vol.inputs['Anisotropy'].default_value = anisotropy
    nt.links.new(vol.outputs['Volume'], out.inputs['Volume'])
    return mat


def make_cloud_wisp_mat(name='NightCloudWisp', seed_offset=(0.0, 0.0, 0.0), max_alpha=0.62):
    """Multi-octave wispy translucent night cloud veil drifting directly across the giant moon face (ref_02/ref_03)."""
    mat = bpy.data.materials.new(name)
    nt = mat.node_tree
    bsdf = nt.nodes.get('Principled BSDF')
    bsdf.inputs['Base Color'].default_value = hex_rgba('#708fa1')
    bsdf.inputs['Emission Color'].default_value = hex_rgba('#3b5566')
    bsdf.inputs['Emission Strength'].default_value = 0.36
    bsdf.inputs['Roughness'].default_value = 1.0
    if 'Specular IOR Level' in bsdf.inputs:
        bsdf.inputs['Specular IOR Level'].default_value = 0.0

    tc = nt.nodes.new('ShaderNodeTexCoord')

    # Soft elliptical radial edge fade so plane edges are 100% invisible
    sub = nt.nodes.new('ShaderNodeVectorMath')
    sub.operation = 'SUBTRACT'
    sub.inputs[1].default_value = (0.5, 0.5, 0.0)
    nt.links.new(tc.outputs['UV'], sub.inputs[0])

    vlen = nt.nodes.new('ShaderNodeVectorMath')
    vlen.operation = 'LENGTH'
    nt.links.new(sub.outputs['Vector'], vlen.inputs[0])

    edge_fade = nt.nodes.new('ShaderNodeMapRange')
    edge_fade.clamp = True
    edge_fade.inputs['From Min'].default_value = 0.15
    edge_fade.inputs['From Max'].default_value = 0.49
    edge_fade.inputs['To Min'].default_value = 1.0
    edge_fade.inputs['To Max'].default_value = 0.0
    nt.links.new(vlen.outputs['Value'], edge_fade.inputs['Value'])

    # Anisotropic horizontally-stretched wispy cloud noise with domain warping
    mp = nt.nodes.new('ShaderNodeMapping')
    mp.inputs['Location'].default_value = seed_offset
    mp.inputs['Scale'].default_value = (1.35, 2.8, 1.0)
    nt.links.new(tc.outputs['UV'], mp.inputs['Vector'])

    n_warp = nt.nodes.new('ShaderNodeTexNoise')
    n_warp.inputs['Scale'].default_value = 2.6
    n_warp.inputs['Detail'].default_value = 6.0
    n_warp.inputs['Roughness'].default_value = 0.62
    nt.links.new(mp.outputs['Vector'], n_warp.inputs['Vector'])

    mix_w = nt.nodes.new('ShaderNodeMix')
    mix_w.data_type = 'VECTOR'
    mix_w.inputs['Factor'].default_value = 0.22
    nt.links.new(mp.outputs['Vector'], mix_w.inputs[4])
    nt.links.new(n_warp.outputs['Color'], mix_w.inputs[5])

    n = nt.nodes.new('ShaderNodeTexNoise')
    n.inputs['Scale'].default_value = 3.2
    n.inputs['Detail'].default_value = 10.0
    n.inputs['Roughness'].default_value = 0.68
    nt.links.new(mix_w.outputs[1], n.inputs['Vector'])

    nramp = nt.nodes.new('ShaderNodeMapRange')
    nramp.clamp = True
    nramp.inputs['From Min'].default_value = 0.44
    nramp.inputs['From Max'].default_value = 0.78
    nramp.inputs['To Min'].default_value = 0.0
    nramp.inputs['To Max'].default_value = max_alpha
    nt.links.new(n.outputs['Fac'], nramp.inputs['Value'])

    mul = nt.nodes.new('ShaderNodeMath')
    mul.operation = 'MULTIPLY'
    nt.links.new(edge_fade.outputs['Result'], mul.inputs[0])
    nt.links.new(nramp.outputs['Result'], mul.inputs[1])
    nt.links.new(mul.outputs['Value'], bsdf.inputs['Alpha'])
    return mat


# ==============================================================================
# TERRAIN + WET GRAVEL ROAD + MIRROR RAINWATER PUDDLES
# ==============================================================================

def road_center_x(y):
    """Winding muddy forest track gently bending left past the bridge into dark conifers (exact ref_01!)."""
    bend = -0.045 * max(0.0, y - 18.0) ** 1.28
    return 0.48 * math.sin((y - 5.5) * 0.105) + bend


def terrain_height(x, y):
    rc = road_center_x(y)
    dist_road = abs(x - rc)
    bank = 0.44 * (1.0 - math.exp(-((max(0.0, dist_road - 1.80)) ** 2) / 14.0))
    valley_sides = 0.0028 * (x * x)
    # Keep distant valley flat/slightly dipping past y=32 so NO bright grey hill ridge appears under bridge!
    far_dip = -0.018 * max(0.0, y - 34.0)
    undul = (
        0.20 * math.sin(x * 0.16 + y * 0.11)
        + 0.11 * math.cos(x * 0.32 - y * 0.20)
    )
    rut = 0.0
    if dist_road < 2.2:
        w = math.exp(-((dist_road - 0.74) ** 2) / 0.11)
        rut = -0.075 * w
        p1 = math.exp(-((x - (road_center_x(7.4) - 0.62)) ** 2 / 0.42 + (y - 7.4) ** 2 / 1.35))
        p2 = math.exp(-((x - (road_center_x(8.6) + 0.68)) ** 2 / 0.36 + (y - 8.6) ** 2 / 1.15))
        p3 = math.exp(-((x - (road_center_x(13.2) - 0.38)) ** 2 / 0.48 + (y - 13.2) ** 2 / 1.65))
        rut -= 0.055 * (p1 + p2 + 0.75 * p3)
    return valley_sides * 0.28 + bank + far_dip + undul * (0.20 if dist_road < 2.0 else 0.95) + rut


def build_terrain(col, mat_terrain):
    """High-resolution terrain around the trail + sharp vertex masks for Road & standing Rainwater Puddles."""
    bm = bmesh.new()
    xs = []
    for i in range(18):
        t = i / 18.0
        xs.append(-75.0 + (75.0 - 9.0) * (t ** 0.72))
    for i in range(76):
        xs.append(-9.0 + 18.0 * (i / 76.0))
    for i in range(1, 19):
        t = i / 18.0
        xs.append(9.0 + (75.0 - 9.0) * (t ** 1.38))

    ys = []
    for i in range(8):
        ys.append(-10.0 + 12.0 * (i / 8.0))
    for i in range(104):
        ys.append(2.0 + 36.0 * (i / 104.0))
    for i in range(1, 36):
        t = i / 35.0
        ys.append(38.0 + 82.0 * (t ** 1.25))

    verts = []
    for y in ys:
        row = []
        for x in xs:
            z = terrain_height(x, y)
            row.append(bm.verts.new((x, y, z)))
        verts.append(row)

    for iy in range(len(ys) - 1):
        for ix in range(len(xs) - 1):
            bm.faces.new((verts[iy][ix], verts[iy][ix + 1], verts[iy + 1][ix + 1], verts[iy + 1][ix]))

    mesh = bpy.data.meshes.new('PNW_ForestTerrainMesh')
    bm.to_mesh(mesh)
    bm.free()

    road_attr = mesh.attributes.new(name='RoadMask', type='FLOAT', domain='POINT')
    puddle_attr = mesh.attributes.new(name='PuddleMask', type='FLOAT', domain='POINT')

    road_vals = []
    puddle_vals = []
    for v in mesh.vertices:
        x, y = v.co.x, v.co.y
        rc = road_center_x(y)
        d = abs(x - rc)
        wiggle = 0.24 * math.sin(y * 0.75) + 0.14 * math.cos(y * 1.9 + x)
        rm = max(0.0, min(1.0, 1.0 - (d - (1.42 + wiggle)) / 0.80))
        if y > 48.0:
            rm *= max(0.0, 1.0 - (y - 48.0) / 14.0)
        road_vals.append(rm)

        # Crisp reflective rainwater puddles in the foreground wheel ruts (matching ref_01!)
        p1 = math.exp(-((x - (road_center_x(6.3) - 0.56)) ** 2 / 0.34 + (y - 6.3) ** 2 / 1.15))
        p2 = math.exp(-((x - (road_center_x(7.8) + 0.60)) ** 2 / 0.32 + (y - 7.8) ** 2 / 1.10))
        p3 = math.exp(-((x - (road_center_x(11.6) - 0.32)) ** 2 / 0.38 + (y - 11.6) ** 2 / 1.55))
        p4 = math.exp(-((x - (road_center_x(16.2) + 0.28)) ** 2 / 0.30 + (y - 16.2) ** 2 / 1.40))
        pm = max(0.0, min(1.0, (max(p1, p2, p3 * 0.90, p4 * 0.78) - 0.22) / 0.18))
        puddle_vals.append(pm)

    road_attr.data.foreach_set('value', road_vals)
    puddle_attr.data.foreach_set('value', puddle_vals)

    obj = bpy.data.objects.new('PNW_ForestTerrain', mesh)
    obj.data.materials.append(mat_terrain)
    set_smooth(obj)
    link_obj(obj, col)
    return obj


# ==============================================================================
# CC0 PHOTOGRAMMETRY ASSET IMPORTER + HARDWARE INSTANCING
# ==============================================================================

def import_gltf_meshes(asset_id, keep_names=None, center_base=True):
    """Import a CC0 glTF once and recenter each mesh's bottom-base pivot cleanly to (0, 0, 0)."""
    gltfs = glob.glob(os.path.join(MOD_DIR, asset_id, "*.gltf"))
    if not gltfs:
        print(f"[WARN] Missing glTF for {asset_id}")
        return []
    before = set(bpy.data.objects.keys())
    bpy.ops.import_scene.gltf(filepath=gltfs[0])
    after = [bpy.data.objects[k] for k in bpy.data.objects.keys() if k not in before]

    meshes = []
    for o in after:
        if o.type == 'MESH' and (keep_names is None or any(kn in o.name for kn in keep_names)):
            m = o.data
            if o.matrix_world != Matrix.Identity(4):
                m.transform(o.matrix_world)
            if center_base and len(m.vertices) > 0:
                step = max(1, len(m.vertices) // 20000)
                sample = [m.vertices[i].co for i in range(0, len(m.vertices), step)]
                zs = [c.z for c in sample]
                z_min, z_max = min(zs), max(zs)
                base_pts = [c for c in sample if c.z <= z_min + (z_max - z_min) * 0.14]
                if not base_pts:
                    base_pts = sample
                cx = sum(c.x for c in base_pts) / len(base_pts)
                cy = sum(c.y for c in base_pts) / len(base_pts)
                m.transform(Matrix.Translation((-cx, -cy, -z_min)))
                print(f"  [PIVOT] {o.name}: h={z_max - z_min:.2f}m, recentered -> (0,0,0)")
            meshes.append((o.name, m))
        bpy.data.objects.remove(o, do_unlink=True)
    return meshes


def enhance_tree_bark_and_foliage(firs, mat_pine_bark):
    for _, m in firs:
        for i, mat in enumerate(m.materials):
            if mat and ('bark' in mat.name.lower() or 'trunk' in mat.name.lower() or i == 0):
                m.materials[i] = mat_pine_bark


def darken_foliage_materials(meshes, tint=(0.55, 0.62, 0.56), coat=0.22):
    done = set()
    for _, m in meshes:
        for mat in m.materials:
            if not mat or mat.name in done or not mat.use_nodes:
                continue
            done.add(mat.name)
            nt = mat.node_tree
            bsdf = None
            for n in nt.nodes:
                if n.type == 'BSDF_PRINCIPLED':
                    bsdf = n
                    break
            if not bsdf:
                continue
            bc = bsdf.inputs['Base Color']
            if bc.is_linked:
                src = bc.links[0].from_socket
                nt.links.remove(bc.links[0])
                mix = nt.nodes.new('ShaderNodeMix')
                mix.data_type = 'RGBA'
                mix.blend_type = 'MULTIPLY'
                mix.inputs['Factor'].default_value = 1.0
                nt.links.new(src, mix.inputs[6])
                mix.inputs[7].default_value = (*tint, 1.0)
                nt.links.new(mix.outputs[2], bc)
            if 'Coat Weight' in bsdf.inputs:
                bsdf.inputs['Coat Weight'].default_value = coat
                bsdf.inputs['Coat Roughness'].default_value = 0.35


def populate_photoreal_forest_and_undergrowth(col_trees, col_foliage, mat_pine_bark, moon_pos, cam2_pos):
    """
    Scatter hardware-instanced real photogrammetry Douglas-fir trees + lush low-sunk evergreen saplings
    behind the bridge (ZERO bare grey valley floor!) + roadside ferns, grass, mossy rocks, dark twigs.
    Uses true 3D cone sightline protection for the moon instead of clearing a 14m wide ground corridor!
    """
    print("[ASSETS] Importing CC0 photogrammetry fir trees & forest undergrowth...")
    firs = import_gltf_meshes('fir_tree_01', keep_names=['fir_tree_01_b_LOD0', 'fir_tree_01_c_LOD0'], center_base=True)
    ferns = import_gltf_meshes('fern_02', center_base=True)
    grasses = import_gltf_meshes('grass_medium_01', keep_names=['large', 'mid', 'tall'], center_base=True)
    rocks = import_gltf_meshes('rock_moss_set_01', center_base=True)
    branches = import_gltf_meshes('dry_branches_medium_01', center_base=True)

    darken_foliage_materials(firs, tint=(0.38, 0.45, 0.39), coat=0.20)
    enhance_tree_bark_and_foliage(firs, mat_pine_bark)
    darken_foliage_materials(ferns, tint=(0.36, 0.43, 0.31), coat=0.25)
    darken_foliage_materials(grasses, tint=(0.34, 0.41, 0.29), coat=0.22)
    darken_foliage_materials(rocks, tint=(0.40, 0.44, 0.40), coat=0.30)
    # Darken wet forest twigs so they NEVER look like bleached white sticks!
    darken_foliage_materials(branches, tint=(0.18, 0.16, 0.14), coat=0.35)

    rng = random.Random(20261209)

    def place_inst(name, mesh, loc, rot_z=0.0, scale=1.0, tilt=(0.0, 0.0), col=col_trees):
        o = bpy.data.objects.new(name, mesh)
        o.location = loc
        o.rotation_euler = (tilt[0], tilt[1], rot_z)
        o.scale = (scale, scale, scale) if isinstance(scale, (int, float)) else scale
        link_obj(o, col)
        return o

    # True 3D Moon Sightline Clearance Test from cam2 -> moon_pos:
    # Only prevents a tree TOP from slicing across the Moon disc itself!
    ray_dir = (moon_pos - cam2_pos).normalized()
    ray_dist = (moon_pos - cam2_pos).length

    def blocks_moon_disc(tx, ty, est_top_z, margin=1.5):
        if ty <= cam2_pos.y + 1.5 or ty >= moon_pos.y + 4.0:
            return False
        t = (ty - cam2_pos.y) / max(0.001, ray_dir.y)
        if t <= 0.0 or t >= ray_dist:
            return False
        p_ray = cam2_pos + ray_dir * t
        # Moon cone radius at parameter t (radius 7.6 at moon_pos -> slightly narrower for dramatic edge framing!)
        cone_r = (t / ray_dist) * 8.4 + margin
        # Check horizontal distance and whether tree top enters lower half of moon cone
        dx = abs(tx - p_ray.x)
        return (dx < cone_r) and (est_top_z > p_ray.z - cone_r * 0.92)

    fir_hero = firs[0][1] if len(firs) > 0 else None
    fir_fast = firs[-1][1] if len(firs) > 0 else None

    # --- 1. HERO FRAMING DOUGLAS-FIR TRUNKS (EXACT ref_01 & ref_02 composition!) ---
    hero_tree_specs = [
        # (x, y, scale_xy, scale_z, rot_z, use_hero)
        # Left foreground massive framing trunk flanking bridge left trestle (ref_01!)
        (-3.3, 10.6, 1.50, 1.75, 0.7, True),
        (-5.9, 13.8, 1.55, 1.85, 2.2, True),
        # Right foreground massive framing trunk flanking bridge right side (kept cleanly outside cabin sightline!)
        (3.9, 10.8, 1.48, 1.75, 4.1, True),
        (7.1, 13.5, 1.45, 1.72, 1.3, True),
        # Close top-corner overhanging needle canopy framers (ref_01!)
        (-4.7, 6.2, 1.30, 1.45, 2.9, True),
        (4.9, 6.4, 1.30, 1.45, 5.4, True),
        # Mid-depth forest framing flanking the winding road behind the bridge
        (-5.2, 20.5, 1.38, 1.58, 1.8, False),
        (5.5, 20.8, 1.36, 1.55, 0.4, False),
        # Iconic ref_02 moon-framing towering Douglas-firs around cam2 (cleanly framing left & right, leaving lower-left belly & tendrils in open misty sky!)
        (-7.8, 33.2, 1.58, 1.85, 1.5, True),
        (5.8, 33.2, 1.62, 1.88, 4.6, True),
        (-10.4, 36.8, 1.65, 1.92, 0.9, False),
        (9.0, 37.2, 1.65, 1.92, 3.2, False),
        # Close overhang boughs for cam2 top-left & top-right framing (ref_02 — cleanly outside moon & tendrils!)
        (-6.8, 30.2, 1.25, 1.42, 2.1, True),
        (5.0, 30.0, 1.28, 1.45, 5.2, True),
        # Subtle misty fir spire peeking across lower-right rim of the moon (EXACT ref_02 silhouette!)
        (1.95, 41.8, 0.86, 1.08, 2.5, False),
    ]
    for i, (tx, ty, sxy, sz, rz, is_hero) in enumerate(hero_tree_specs):
        tz = terrain_height(tx, ty) - 0.30
        m = fir_hero if (is_hero and fir_hero) else fir_fast
        if m:
            place_inst(f'HeroFir_{i:02d}', m, (tx, ty, tz), rot_z=rz,
                       scale=(sxy, sxy, sz),
                       tilt=(rng.uniform(-0.02, 0.02), rng.uniform(-0.02, 0.02)), col=col_trees)

    # --- 2. DENSE PNW FOREST WALLS + BACKGROUND DEPTH BEHIND BRIDGE (~170 trees) ---
    if fir_fast:
        idx = 0
        # A. Dense forest flanking road & closing the far bend past y=26m (zero bare bowling alley!)
        for _ in range(135):
            ty = rng.uniform(9.0, 68.0)
            rc = road_center_x(ty)
            # Tighter clearance along trail behind bridge so misty pines hug the winding path (ref_01!)
            min_clear = 3.2 if ty < 26.0 else 2.1
            if ty > 34.0 and rng.random() < 0.35:
                # Trees closing the winding forest background in the distance (below moon sightline!)
                tx = rc + rng.uniform(-8.0, 8.0)
            else:
                side = -1 if rng.random() < 0.5 else 1
                tx = rc + side * rng.uniform(min_clear, min_clear + 26.0)
            # Clear cabin footprint (11.4, 27.5) & cabin window sightline from S02a
            if math.hypot(tx - 11.4, ty - 27.5) < 5.6:
                continue
            # Clear bridge deck collision corridor (+13.5 deg angle!)
            if abs(ty - (16.0 + tx * math.tan(math.radians(13.5)))) < 2.2 and abs(tx) < 12.0:
                continue
            # Keep immediate cam2 walking zone AND open moon sightline frame (y in 27..43, x in -7..5) cleanly clear
            # so NO stray left fir branch covers the hero bruised crimson belly & drooping tendrils in S02b/S04a!
            if math.hypot(tx - cam2_pos.x, ty - cam2_pos.y) < 3.6:
                continue
            if 26.0 <= ty <= 43.0 and -7.2 <= tx <= 5.2:
                continue

            sc = rng.uniform(0.85, 1.55)
            z_sc = sc * rng.uniform(1.05, 1.28)
            tz = terrain_height(tx, ty) - 0.85
            est_top = tz + 15.5 * z_sc
            if blocks_moon_disc(tx, ty, est_top, margin=1.2):
                # Shorten/sink slightly so it forms the jagged misty treeline BELOW the moon (ref_02!)
                sc = rng.uniform(0.68, 0.92)
                z_sc = sc * 1.05
                tz = terrain_height(tx, ty) - 2.2
                if blocks_moon_disc(tx, ty, tz + 15.5 * z_sc, margin=0.8):
                    continue
            place_inst(f'ForestFir_{idx:03d}', fir_fast, (tx, ty, tz),
                       rot_z=rng.uniform(0, 2 * math.pi),
                       scale=(sc, sc, z_sc),
                       tilt=(rng.uniform(-0.03, 0.03), rng.uniform(-0.03, 0.03)), col=col_trees)
            idx += 1

        # B. LOW-SUNK EVERGREEN SAPLINGS & DENSE CONIFER UNDERSTORY BEHIND BRIDGE (y=18..56)!
        # Sinks the lush green upper crown of fir_tree_01 deep into the soil so 4–7m of dense mossy pine boughs
        # completely eliminate the bare grey valley floor under the bridge while staying well BELOW the moon!
        for i in range(65):
            ty = rng.uniform(18.0, 56.0)
            rc = road_center_x(ty)
            if ty < 32.0:
                side = -1 if (i % 2 == 0) else 1
                tx = rc + side * rng.uniform(2.0, 14.0)
            else:
                tx = rc + rng.uniform(-16.0, 16.0)
            if math.hypot(tx - 11.4, ty - 27.5) < 5.0:
                continue
            if math.hypot(tx - cam2_pos.x, ty - cam2_pos.y) < 3.0:
                continue
            sc = rng.uniform(0.55, 0.92)
            # Sink base 5.5..8.5m below soil so only lush conifer boughs & tips emerge (3–7m tall)
            tz = terrain_height(tx, ty) - rng.uniform(5.2, 8.2) * sc
            place_inst(f'UnderstoryFir_{i:03d}', fir_fast, (tx, ty, tz),
                       rot_z=rng.uniform(0, 2 * math.pi),
                       scale=(sc * 1.15, sc * 1.15, sc * 0.95),
                       tilt=(rng.uniform(-0.06, 0.06), rng.uniform(-0.06, 0.06)), col=col_trees)

        # C. Far misty valley conifer treeline across y=48..92 (serrated PNW silhouette BELOW the moon!)
        for ix in range(-22, 23, 2):
            tx = ix * 1.95 + rng.uniform(-1.1, 1.1)
            ty = rng.uniform(46.0, 88.0)
            tz = terrain_height(tx, ty) - 1.4
            sc = rng.uniform(0.85, 1.25) if abs(tx) < 10.0 else rng.uniform(1.15, 1.65)
            place_inst(f'RidgeFir_{idx:03d}', fir_fast, (tx, ty, tz),
                       rot_z=rng.uniform(0, 2 * math.pi),
                       scale=(sc, sc, sc * rng.uniform(1.05, 1.25)), col=col_trees)
            idx += 1

    # --- 3. LUSH FOREGROUND & MIDGROUND ROADSIDE FERNS, GRASS, MOSSY ROCKS & DARK SHOULDER TWIGS ---
    if ferns:
        for i in range(210):
            fy = rng.uniform(2.8, 38.0)
            rc = road_center_x(fy)
            side = -1 if (i % 2 == 0) else 1
            fx = rc + side * rng.uniform(1.28, 6.2)
            fz = terrain_height(fx, fy) - 0.04
            _, fm = ferns[i % len(ferns)]
            sc = rng.uniform(1.25, 2.35)
            place_inst(f'Fern_{i:03d}', fm, (fx, fy, fz),
                       rot_z=rng.uniform(0, 2 * math.pi), scale=sc,
                       tilt=(rng.uniform(-0.14, 0.14), rng.uniform(-0.14, 0.14)), col=col_foliage)

    if grasses:
        for i in range(200):
            gy = rng.uniform(3.0, 34.0)
            rc = road_center_x(gy)
            side = -1 if rng.random() < 0.5 else 1
            gx = rc + side * rng.uniform(1.22, 5.0)
            gz = terrain_height(gx, gy) - 0.03
            _, gm = grasses[i % len(grasses)]
            sc = rng.uniform(1.6, 3.0)
            place_inst(f'Grass_{i:03d}', gm, (gx, gy, gz),
                       rot_z=rng.uniform(0, 2 * math.pi), scale=sc, col=col_foliage)

    if rocks:
        for i in range(26):
            ry = rng.uniform(4.2, 30.0)
            rc = road_center_x(ry)
            side = -1 if (i % 2 == 0) else 1
            rx = rc + side * rng.uniform(1.65, 5.5)
            rz = terrain_height(rx, ry) - 0.08
            _, rm = rocks[i % len(rocks)]
            sc = rng.uniform(0.18, 0.50)
            place_inst(f'MossRock_{i:02d}', rm, (rx, ry, rz),
                       rot_z=rng.uniform(0, 2 * math.pi), scale=sc, col=col_foliage)

    if branches:
        # ONLY along muddy shoulders (NEVER piled in the middle of the trail blocking puddles!)
        for i in range(20):
            by = rng.uniform(4.5, 22.0)
            rc = road_center_x(by)
            side = -1 if (i % 2 == 0) else 1
            bx = rc + side * rng.uniform(1.30, 3.10)
            bz = terrain_height(bx, by) + 0.005
            _, bm_mesh = branches[i % len(branches)]
            sc = rng.uniform(0.35, 0.72)
            place_inst(f'Twig_{i:02d}', bm_mesh, (bx, by, bz),
                       rot_z=rng.uniform(0, 2 * math.pi), scale=sc, col=col_foliage)


# ==============================================================================
# HERO 140-METER ELEVATED WOODEN PLATFORM SKYBRIDGE (ref_01, ref_04, ref_06)
# ==============================================================================

def add_box_uv(name, size, loc, rot=(0, 0, 0), mat=None, col=None, parent=None, bevel=0.012):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    sx, sy, sz = size
    for v in bm.verts:
        v.co.x *= sx
        v.co.y *= sy
        v.co.z *= sz
    if bevel > 0.001:
        bmesh.ops.bevel(bm, geom=bm.edges[:], offset=bevel, segments=2, affect='EDGES', clamp_overlap=True)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc
    obj.rotation_euler = rot
    if mat:
        obj.data.materials.append(mat)
    link_obj(obj, col)
    if parent:
        obj.parent = parent
    return obj


def add_cyl(name, r1, r2, depth, loc, rot=(0, 0, 0), mat=None, col=None, parent=None, segs=12):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r1, radius2=r2, depth=depth)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc
    obj.rotation_euler = rot
    if mat:
        obj.data.materials.append(mat)
    set_smooth(obj)
    link_obj(obj, col)
    if parent:
        obj.parent = parent
    return obj


def build_torch_mesh(name, mat_wood, mat_char):
    """Chunky readable unlit Terraria survival wooden torch (wooden handle + thick wrapped tar/burlap head)."""
    bm = bmesh.new()
    # Wooden stick (height 0.54m)
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=8, radius1=0.028, radius2=0.038, depth=0.52)
    for v in bm.verts:
        v.co.z += 0.26
    # Thick wrapped dark burlap/tar head at top (z = 0.48..0.74) so silhouette reads unmistakably as torch!
    ret = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=10, radius1=0.062, radius2=0.052, depth=0.24)
    head_verts = ret['verts']
    for v in head_verts:
        v.co.z += 0.62
    for f in bm.faces:
        if all(v in head_verts for v in f.verts):
            f.material_index = 1
        else:
            f.material_index = 0
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(mat_wood)
    mesh.materials.append(mat_char)
    return mesh


def build_wooden_skybridge_140m(col, mat_plank_light, mat_timber_dark, mat_char):
    """
    Build the iconic 140m elevated Terraria Wooden Platform Skybridge (ref_01, ref_04, ref_06):
      - Angled -15.5 deg across the forest road for dynamic diagonal ref_01 perspective!
      - Heavy X-braced timber trestle bents flanking road cleanly at x = -3.8m and +4.2m
      - Individual weathered rough-hewn deck planks + double horizontal timber guardrails + bold unlit torches
    """
    root = bpy.data.objects.new('WoodenSkybridge_140m', None)
    road_z = terrain_height(road_center_x(16.0), 16.0)
    deck_z = road_z + 4.78
    root.location = (0.0, 16.0, deck_z)
    # +13.5 deg puts LEFT span closer/higher and recesses right span toward cabin (EXACT ref_01 diagonal!)
    root.rotation_euler = (0.0, 0.0, math.radians(13.5))
    link_obj(root, col)

    bridge_len = 136.0
    deck_w = 1.85

    # 1. Twin heavy longitudinal stringer beams running full length (slightly sleeker timber profile)
    for sy in (-0.68, 0.68):
        add_box_uv(f'BridgeStringer_{sy:+.2f}', (bridge_len, 0.16, 0.22), (0.0, sy, -0.14),
                   mat=mat_timber_dark, col=col, parent=root, bevel=0.012)

    # 2. Individual rough-hewn deck planks
    rng = random.Random(140)
    bm_planks = bmesh.new()
    plank_pitch = 0.24
    n_planks = int(bridge_len / plank_pitch)
    for i in range(n_planks):
        px = -bridge_len * 0.5 + (i + 0.5) * plank_pitch
        pw = plank_pitch - rng.uniform(0.024, 0.038)
        pl = deck_w + rng.uniform(-0.08, 0.08)
        pt = 0.052 + rng.uniform(-0.005, 0.006)
        dz = rng.uniform(-0.007, 0.007)
        rx = rng.uniform(-0.009, 0.009)
        ry = rng.uniform(-0.007, 0.007)
        m_loc = Matrix.Translation((px, rng.uniform(-0.02, 0.02), dz)) @ Euler((rx, ry, 0.0)).to_matrix().to_4x4()
        m_scale = Matrix.Diagonal((pw, pl, pt, 1.0))
        bmesh.ops.create_cube(bm_planks, size=1.0, matrix=m_loc @ m_scale)
    mesh_planks = bpy.data.meshes.new('BridgeDeckPlanksMesh')
    bm_planks.to_mesh(mesh_planks)
    bm_planks.free()
    obj_planks = bpy.data.objects.new('BridgeDeckPlanks', mesh_planks)
    obj_planks.data.materials.append(mat_plank_light)
    obj_planks.parent = root
    link_obj(obj_planks, col)

    # 3. Double horizontal timber guardrails
    for sy in (-0.90, 0.90):
        add_box_uv(f'BridgeRailTop_{sy:+.2f}', (bridge_len, 0.075, 0.09), (0.0, sy, 1.00),
                   mat=mat_plank_light, col=col, parent=root, bevel=0.008)
        add_box_uv(f'BridgeRailMid_{sy:+.2f}', (bridge_len, 0.065, 0.08), (0.0, sy, 0.52),
                   mat=mat_plank_light, col=col, parent=root, bevel=0.008)
        add_box_uv(f'BridgeCurb_{sy:+.2f}', (bridge_len, 0.08, 0.095), (0.0, sy * 0.96, 0.07),
                   mat=mat_timber_dark, col=col, parent=root, bevel=0.008)

    # 4. Vertical railing posts + UNLIT Terraria torches every 2.0m
    bm_posts = bmesh.new()
    torch_mesh = build_torch_mesh('UnlitWoodenTorchMesh', mat_timber_dark, mat_char)
    post_xs = [x for x in range(-66, 67, 2)]
    for idx, px in enumerate(post_xs):
        for sy in (-0.90, 0.90):
            m_post = Matrix.Translation((px, sy, 0.50)) @ Matrix.Diagonal((0.10, 0.10, 1.22, 1.0))
            bmesh.ops.create_cube(bm_posts, size=1.0, matrix=m_post)
        if abs(px) <= 32:
            t_obj = bpy.data.objects.new(f'BridgeTorch_{px:+03d}', torch_mesh)
            t_obj.location = (px, -0.90, 1.04)
            t_obj.rotation_euler = (rng.uniform(-0.04, 0.04), rng.uniform(-0.04, 0.04), rng.uniform(0, 6.28))
            t_obj.parent = root
            link_obj(t_obj, col)
    mesh_posts = bpy.data.meshes.new('BridgeRailPostsMesh')
    bm_posts.to_mesh(mesh_posts)
    bm_posts.free()
    obj_posts = bpy.data.objects.new('BridgeRailPosts', mesh_posts)
    obj_posts.data.materials.append(mat_plank_light)
    obj_posts.parent = root
    link_obj(obj_posts, col)

    # 5. Heavy Timber Trestle Support Bents
    bent_xs = [-3.9, 4.1] + [x for x in range(-60, -10, 8)] + [x for x in range(12, 62, 8)]
    bm_trestle = bmesh.new()

    def add_beam_bm(p0, p1, thick=0.16):
        v0, v1 = Vector(p0), Vector(p1)
        mid = (v0 + v1) * 0.5
        d = v1 - v0
        ln = d.length
        if ln < 0.05:
            return
        rot = d.normalized().to_track_quat('Z', 'Y').to_matrix().to_4x4()
        mat_m = Matrix.Translation(mid) @ rot @ Matrix.Diagonal((thick, thick, ln, 1.0))
        bmesh.ops.create_cube(bm_trestle, size=1.0, matrix=mat_m)

    for bx in bent_xs:
        h_leg = 6.5
        for sy in (-0.78, 0.78):
            add_beam_bm((bx, sy, -h_leg), (bx, sy, -0.14), thick=0.20)
        add_beam_bm((bx, -1.00, -0.30), (bx, 1.00, -0.30), thick=0.18)
        add_beam_bm((bx, -0.82, -2.75), (bx, 0.82, -2.75), thick=0.14)
        add_beam_bm((bx, -0.76, -0.50), (bx, 0.76, -2.65), thick=0.11)
        add_beam_bm((bx, 0.76, -0.50), (bx, -0.76, -2.65), thick=0.11)
        add_beam_bm((bx, -0.76, -2.85), (bx, 0.76, -5.05), thick=0.11)
        add_beam_bm((bx, 0.76, -2.85), (bx, -0.76, -5.05), thick=0.11)
        for sy in (-0.68, 0.68):
            add_beam_bm((bx, sy, -1.65), (bx - 1.50, sy, -0.20), thick=0.13)
            add_beam_bm((bx, sy, -1.65), (bx + 1.50, sy, -0.20), thick=0.13)

    mesh_trestle = bpy.data.meshes.new('BridgeTrestleBentsMesh')
    bm_trestle.to_mesh(mesh_trestle)
    bm_trestle.free()
    obj_trestle = bpy.data.objects.new('BridgeTrestleBents', mesh_trestle)
    obj_trestle.data.materials.append(mat_timber_dark)
    obj_trestle.parent = root
    link_obj(obj_trestle, col)

    return root


# ==============================================================================
# RANGER CABIN (WITH HINGED DOOR + SUBTLE WARM WINDOW) & FLOODLIGHT POLE
# ==============================================================================

def build_sagging_cable(name, p0, p1, sag=0.9, radius=0.015, mat=None, col=None, segs=22):
    bm = bmesh.new()
    pts = []
    for i in range(segs + 1):
        t = i / segs
        p = p0.lerp(p1, t)
        p.z -= sag * 4.0 * t * (1.0 - t)
        pts.append(p)
    rings = []
    n_sides = 6
    for i, p in enumerate(pts):
        tang = (pts[min(i + 1, segs)] - pts[max(i - 1, 0)]).normalized()
        up = Vector((0, 0, 1)) if abs(tang.z) < 0.95 else Vector((1, 0, 0))
        s1 = tang.cross(up).normalized()
        s2 = tang.cross(s1).normalized()
        rings.append([bm.verts.new(p + (s1 * math.cos(2 * math.pi * s / n_sides) +
                                        s2 * math.sin(2 * math.pi * s / n_sides)) * radius)
                      for s in range(n_sides)])
    for i in range(segs):
        for s in range(n_sides):
            sn = (s + 1) % n_sides
            bm.faces.new((rings[i][s], rings[i][sn], rings[i + 1][sn], rings[i + 1][s]))
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    if mat:
        obj.data.materials.append(mat)
    set_smooth(obj)
    link_obj(obj, col)
    return obj


def build_ranger_cabin_and_pole(col, mat_cabin_wood, mat_trim, mat_roof, mat_rust,
                                mat_warm_interior, mat_warm_porch, mat_lamp_cold):
    """
    Weathered log Ranger Cabin tucked deeper in the right pines (11.4, 27.5) — subtle eerie warm window peek in
    S02a (exact ref_01 restraint!) AND hero right anchor in S06/S07 CAM-04 watchtower & S08 dawn shot!
    FloodPole placed behind bridge (-9.6, 22.0) so PowerWire_Cabin stays cleanly OUT of S02a's open archway!
    """
    cx, cy = 11.4, 27.5
    cz = terrain_height(cx, cy) - 0.25
    root = bpy.data.objects.new('RangerCabinRoot', None)
    root.location = (cx, cy, cz)
    root.rotation_euler = (0.0, 0.0, math.radians(-34.0))
    link_obj(root, col)

    cw, cd, ch = 5.4, 4.6, 2.95
    ridge_h = 1.55
    hw, hd = cw * 0.5, cd * 0.5

    add_box_uv('CabinBody', (cw, cd, ch), (0, 0, ch * 0.5), mat=mat_cabin_wood, col=col, parent=root)
    for iz in range(7):
        add_box_uv(f'CabinLog_{iz}', (cw + 0.09, cd + 0.09, 0.11), (0, 0, 0.22 + iz * 0.44),
                   mat=mat_trim, col=col, parent=root, bevel=0.015)

    bm = bmesh.new()
    v_fl, v_fr, v_ft = bm.verts.new((-hw, -hd, ch)), bm.verts.new((hw, -hd, ch)), bm.verts.new((0, -hd, ch + ridge_h))
    v_bl, v_br, v_bt = bm.verts.new((-hw, hd, ch)), bm.verts.new((hw, hd, ch)), bm.verts.new((0, hd, ch + ridge_h))
    bm.faces.new((v_fl, v_fr, v_ft))
    bm.faces.new((v_br, v_bl, v_bt))
    bm.faces.new((v_fl, v_ft, v_bt, v_bl))
    bm.faces.new((v_fr, v_br, v_bt, v_ft))
    gm = bpy.data.meshes.new('CabinGableMesh')
    bm.to_mesh(gm)
    bm.free()
    g_obj = bpy.data.objects.new('CabinGable', gm)
    g_obj.data.materials.append(mat_cabin_wood)
    g_obj.parent = root
    link_obj(g_obj, col)

    slope_ang = math.atan2(ridge_h, hw)
    slope_len = math.hypot(hw + 0.60, ridge_h * ((hw + 0.60) / hw))
    mid_x = (hw + 0.60) * 0.5
    mid_z = ch + ridge_h - (mid_x * (ridge_h / hw)) + 0.10
    add_box_uv('CabinRoofL', (slope_len, cd + 1.5, 0.12), (-mid_x, -0.25, mid_z),
               rot=(0, -slope_ang, 0), mat=mat_roof, col=col, parent=root)
    add_box_uv('CabinRoofR', (slope_len, cd + 1.5, 0.12), (mid_x, -0.25, mid_z),
               rot=(0, slope_ang, 0), mat=mat_roof, col=col, parent=root)
    add_box_uv('CabinRidge', (0.24, cd + 1.55, 0.16), (0, -0.25, ch + ridge_h + 0.14),
               mat=mat_roof, col=col, parent=root)
    add_cyl('CabinChimney', 0.14, 0.14, 1.55, (1.25, 0.55, ch + ridge_h + 0.45), mat=mat_rust, col=col, parent=root)

    add_box_uv('PorchDeck', (cw + 0.25, 1.20, 0.22), (0, -hd - 0.58, 0.12), mat=mat_trim, col=col, parent=root)
    for px in (-hw + 0.15, -0.60, hw - 0.15):
        add_box_uv(f'PorchPost_{px:+.1f}', (0.12, 0.12, ch), (px, -hd - 0.90, ch * 0.5), mat=mat_trim, col=col, parent=root)

    add_box_uv('CabinDoorInteriorGlow', (0.90, 0.02, 2.02), (-1.45, -hd - 0.01, 1.12),
               mat=mat_warm_interior, col=col, parent=root, bevel=0.0)
    door_hinge = bpy.data.objects.new('CabinDoorHinge', None)
    door_hinge.location = (-1.925, -hd - 0.04, 1.12)
    door_hinge.rotation_euler = (0.0, 0.0, 0.0)
    door_hinge.parent = root
    link_obj(door_hinge, col)
    add_box_uv('CabinDoor', (0.95, 0.08, 2.04), (0.475, 0.0, 0.0), mat=mat_trim, col=col, parent=door_hinge)

    # Compact, subtle warm mullioned windows (recessed with trim frame — exact ref_01 muted glow!)
    add_box_uv('CabinWindowGlow', (0.82, 0.06, 0.72), (0.95, -hd - 0.01, 1.60),
               mat=mat_warm_interior, col=col, parent=root, bevel=0.0)
    add_box_uv('CabinWinMullV', (0.06, 0.12, 0.78), (0.95, -hd - 0.03, 1.60), mat=mat_trim, col=col, parent=root, bevel=0.0)
    add_box_uv('CabinWinMullH', (0.88, 0.12, 0.06), (0.95, -hd - 0.03, 1.60), mat=mat_trim, col=col, parent=root, bevel=0.0)

    add_box_uv('CabinSideWinGlow', (0.06, 0.66, 0.68), (-hw - 0.01, -0.35, 1.58),
               mat=mat_warm_interior, col=col, parent=root, bevel=0.0)
    add_box_uv('CabinSideMullV', (0.12, 0.06, 0.74), (-hw - 0.03, -0.35, 1.58), mat=mat_trim, col=col, parent=root, bevel=0.0)
    add_box_uv('CabinSideMullH', (0.12, 0.72, 0.06), (-hw - 0.03, -0.35, 1.58), mat=mat_trim, col=col, parent=root, bevel=0.0)

    add_cyl('CabinPorchBulb', 0.065, 0.065, 0.10, (-1.45, -hd - 0.18, 2.38), mat=mat_warm_porch, col=col, parent=root)

    # Watchtower security floodlight pole placed behind bridge & off-frame left (-13.5, 24.5) in S02a,
    # ready for S06/S07 CAM-04 watchtower framing without a stray LED dot in S02a!
    px, py = -13.5, 24.5
    pz = terrain_height(px, py)
    pole_h = 9.8
    add_cyl('FloodPole', 0.13, 0.09, pole_h, (px, py, pz + pole_h * 0.5), mat=mat_rust, col=col)
    add_box_uv('FloodArm', (1.25, 0.10, 0.10), (px + 0.45, py, pz + pole_h - 0.35), mat=mat_rust, col=col)
    add_box_uv('FloodHousing', (0.48, 0.32, 0.22), (px + 0.95, py + 0.15, pz + pole_h - 0.50),
               rot=(-0.45, 0.0, -0.35), mat=mat_rust, col=col)
    add_box_uv('FloodLens', (0.40, 0.24, 0.04), (px + 0.98, py + 0.20, pz + pole_h - 0.60),
               rot=(-0.45, 0.0, -0.35), mat=mat_lamp_cold, col=col, bevel=0.0)

    bpy.context.view_layer.update()
    porch_world = root.matrix_world @ Vector((-1.45, -hd - 0.35, 2.28))
    side_win_world = root.matrix_world @ Vector((-hw - 0.45, -0.35, 1.58))
    wire_hook = root.matrix_world @ Vector((-hw, -hd * 0.3, ch + 1.42))
    build_sagging_cable('PowerWire_Cabin', Vector((px, py, pz + pole_h - 0.25)), wire_hook,
                        sag=0.32, radius=0.015, mat=mat_rust, col=col)
    return porch_world, side_win_world, Vector((px + 0.98, py + 0.25, pz + pole_h - 0.65))


# ==============================================================================
# V2 EYE OF CTHULHU PHASE 1 — 2K ORGANIC BRANCHING VASCULAR MAP + ANATOMICAL SHADER
# ==============================================================================

def generate_eoc_vascular_textures():
    """
    Generate crisp 2048x1024 seamless equirectangular anatomical eyeball maps (pure NumPy, ~1s):
      UV Convention on custom EoC_Phase1_Eyeball mesh:
        - v = 0.0 (row 0)   -> +Y rear optic nerve pole (dark crimson bruised flesh root)
        - v = 0.5 (row 512) -> Y = 0 equator (flank seen during lunar disguise)
        - v = 1.0 (row 1023)-> -Y front optical axis (glacial-blue iris + pupil)
        - u in [0, 1)       -> azimuth around optical axis (wraps seamlessly)

    Output PNG (`eoc_vascular_maps.png`, Non-Color RGBA):
      R = Branching crimson capillary vein intensity (replaces artificial Voronoi marble!)
      G = Bruised pinkish-red rear tissue halo (radiates organically around the rear flesh & lower flashlight zone)
      B = Biological micro-bump height (raised veins + subtle organic orange-peel corneal wetness for ref_02 glare!)
    """
    out_path = os.path.join(EOC_TEX_DIR, "eoc_vascular_maps.png")
    W, H = 2048, 1024

    vein_buf = np.zeros((H, W), dtype=np.float32)
    flesh_buf = np.zeros((H, W), dtype=np.float32)

    u_grid = np.linspace(0.0, 1.0, W, endpoint=False, dtype=np.float32)[None, :]
    v_grid = np.linspace(0.0, 1.0, H, dtype=np.float32)[:, None]

    # 1. Organic wavy rear bruised flesh collar around +Y (v=0), extending clearly into lower-left flashlight zone!
    wave = (
        0.048 * np.sin(2.0 * math.pi * (u_grid * 3.0 + 0.15))
        + 0.032 * np.sin(2.0 * math.pi * (u_grid * 7.0 - 0.42))
        + 0.018 * np.cos(2.0 * math.pi * (u_grid * 13.0 + 0.71))
    )
    # Rich bruised crimson flesh lobe reaching into the lower-left/center flashlight belly (u around 0.46..0.72)!
    lobe = 0.22 * np.exp(-(((u_grid - 0.58 + 0.5) % 1.0 - 0.5) ** 2) / 0.024)
    border = 0.24 + wave + lobe
    flesh_buf = np.clip((border - v_grid) / 0.16, 0.0, 1.0) ** 1.25

    # Broad translucent bruised pink-red tissue halo extending further along the lower-left sclera (exact ref_02!)
    bruise_halo = np.clip((border + 0.18 - v_grid) / 0.26, 0.0, 1.0) ** 1.45 * 0.62
    flesh_buf = np.maximum(flesh_buf, bruise_halo)

    # 2. Recursive organic branching crimson arterial trees radiating from +Y rear forward across sclera!
    rng = random.Random(20260401)

    def stamp_soft_disc(buf, cx, cy, rad, val):
        r_int = int(math.ceil(rad + 1.5))
        y0 = max(0, int(cy) - r_int)
        y1 = min(H - 1, int(cy) + r_int)
        if y0 > y1:
            return
        ys = np.arange(y0, y1 + 1, dtype=np.float32)[:, None]
        xs_rel_1d = np.arange(-r_int, r_int + 1, dtype=np.int32)
        xs_idx = (int(round(cx)) + xs_rel_1d) % W
        dx = xs_rel_1d.astype(np.float32)[None, :] - (cx - round(cx))
        dy = ys - cy
        d = np.sqrt(dx * dx + dy * dy)
        w = np.clip(1.0 - (d / max(0.7, rad + 0.9)) ** 2, 0.0, 1.0) * val
        buf[y0:y1 + 1, xs_idx] = np.maximum(buf[y0:y1 + 1, xs_idx], w)

    def grow_vessel(u0, v0, heading, length_v, width_px, intensity, depth):
        steps = max(16, int(length_v * H * 0.65))
        u, v = u0, v0
        ang = heading
        wobble_phase = rng.uniform(0, 6.28)
        wobble_freq = rng.uniform(5.0, 11.5)
        dv_step = length_v / steps
        branch_budget = 3 if depth == 0 else (2 if depth == 1 else (1 if depth == 2 else 0))
        branch_points = sorted([rng.uniform(0.20, 0.80) for _ in range(branch_budget)])
        b_idx = 0

        for s in range(steps):
            t = s / max(1, steps - 1)
            ang += rng.uniform(-0.08, 0.08) + 0.048 * math.sin(t * wobble_freq + wobble_phase)
            ang = max(-1.25, min(1.25, ang))
            sin_lat = max(0.25, math.sin(max(0.06, min(0.94, v)) * math.pi))
            v_next = v + math.cos(ang) * dv_step
            u_next = (u + (math.sin(ang) * dv_step * 0.5) / sin_lat) % 1.0

            if v_next >= 0.82 or v_next <= 0.02:
                break

            # Bold readable width at 44m viewing distance (tapering smoothly from thick roots to crisp capillaries!)
            cur_w = max(1.35, width_px * ((1.0 - 0.72 * t) ** 1.05))
            cur_int = intensity * (1.0 - 0.36 * (t ** 1.25))
            stamp_soft_disc(vein_buf, u_next * W, v_next * H, cur_w, cur_int)
            # Bruised crimson tissue glow around thick arterial trunks
            if depth <= 1 and t < 0.65:
                stamp_soft_disc(flesh_buf, u_next * W, v_next * H, cur_w * 3.8, 0.28 * (1.0 - t))

            if b_idx < len(branch_points) and t >= branch_points[b_idx] and depth < 3:
                b_idx += 1
                side = rng.choice([-1.0, 1.0])
                b_ang = ang + side * rng.uniform(0.36, 0.78)
                grow_vessel(
                    u_next, v_next, b_ang,
                    length_v=length_v * rng.uniform(0.46, 0.72),
                    width_px=cur_w * 0.74,
                    intensity=cur_int * 0.92,
                    depth=depth + 1,
                )
            u, v = u_next, v_next

    # Spawn 40 primary vascular trunks around rear optic root:
    # - Hero lower-left & center belly (u in [0.44, 0.76]): thick, vivid branching arteries creeping far across the moon!
    # - Upper flank (u in [0.24, 0.44]): sparser, eerie long capillaries creeping in from the rim (never boring blank white!)
    for i in range(40):
        u_start = (i / 40.0 + rng.uniform(-0.010, 0.010)) % 1.0
        v_start = rng.uniform(0.08, 0.16)
        in_clean_upper = (0.24 < u_start < 0.44)
        in_hero_lower = (0.44 <= u_start <= 0.76)

        if in_hero_lower:
            len_v = rng.uniform(0.50, 0.68)
            w_px = rng.uniform(7.2, 11.2)
            inten = rng.uniform(0.95, 1.0)
        elif in_clean_upper:
            len_v = rng.uniform(0.34, 0.56)
            w_px = rng.uniform(4.2, 6.6)
            inten = rng.uniform(0.72, 0.92)
        else:
            len_v = rng.uniform(0.38, 0.58)
            w_px = rng.uniform(5.2, 8.2)
            inten = rng.uniform(0.84, 0.98)

        grow_vessel(u_start, v_start, rng.uniform(-0.35, 0.35), len_v, w_px, inten, depth=0)

    # Extra intricate crimson branching web across the lower-left bruised flashlight belly (EXACT ref_02!)
    for _ in range(28):
        u_start = rng.uniform(0.46, 0.74) % 1.0
        v_start = rng.uniform(0.22, 0.48)
        grow_vessel(u_start, v_start, rng.uniform(-0.78, 0.78), rng.uniform(0.20, 0.36),
                    rng.uniform(2.6, 4.6), rng.uniform(0.82, 1.0), depth=1)

    # 3. Biological micro-orange-peel & subtle wet cellular bump in Blue channel (gives ref_02 textured wet glint!)
    rng_np = np.random.default_rng(1337)
    low_noise = rng_np.random((H // 6, W // 6), dtype=np.float32)
    micro = np.repeat(np.repeat(low_noise, 6, axis=0), 6, axis=1)[:H, :W]
    # Pad if integer division truncated a couple pixels
    if micro.shape != (H, W):
        micro_full = np.zeros((H, W), dtype=np.float32)
        micro_full[:micro.shape[0], :micro.shape[1]] = micro
        micro = micro_full
    for _ in range(2):
        micro = (
            micro
            + np.roll(micro, 1, axis=0) + np.roll(micro, -1, axis=0)
            + np.roll(micro, 1, axis=1) + np.roll(micro, -1, axis=1)
        ) * 0.2
    micro = (micro - micro.min()) / max(1e-5, (micro.max() - micro.min()))

    bump_buf = np.clip(0.46 * micro + 0.54 * np.clip(vein_buf * 1.15, 0.0, 1.0), 0.0, 1.0)

    # Write PNG directly via stdlib zlib/struct (100% avoids Blender unsaved ImBuf colorspace flush bug!)
    # Flip vertically [::-1] because PNG row 0 is TOP (UV v=1.0), while v_grid row 0 is BOTTOM (UV v=0.0, +Y rear)!
    rgba_u8 = np.zeros((H, W, 4), dtype=np.uint8)
    rgba_u8[..., 0] = np.clip(vein_buf[::-1] * 255.0, 0, 255).astype(np.uint8)
    rgba_u8[..., 1] = np.clip(flesh_buf[::-1] * 255.0, 0, 255).astype(np.uint8)
    rgba_u8[..., 2] = np.clip(bump_buf[::-1] * 255.0, 0, 255).astype(np.uint8)
    rgba_u8[..., 3] = 255

    def write_png_rgba(path, arr_u8):
        h, w, _ = arr_u8.shape
        raw = b''.join(b'\x00' + arr_u8[y].tobytes() for y in range(h))

        def chunk(ctype, data):
            return struct.pack('>I', len(data)) + ctype + data + struct.pack('>I', zlib.crc32(ctype + data) & 0xffffffff)

        ihdr = struct.pack('>IIBBBBB', w, h, 8, 6, 0, 0, 0)
        png_bytes = (
            b'\x89PNG\r\n\x1a\n'
            + chunk(b'IHDR', ihdr)
            + chunk(b'IDAT', zlib.compress(raw, level=6))
            + chunk(b'IEND', b'')
        )
        with open(path, 'wb') as f:
            f.write(png_bytes)

    write_png_rgba(out_path, rgba_u8)
    img = load_img(out_path, 'Non-Color')
    img.pack()
    print(f"[EOC TEX] Generated 2K branching vascular maps (max vein={vein_buf.max():.2f}, flesh={flesh_buf.max():.2f}) -> {out_path}")
    return img


def make_eoc_v2_disguisable_mat(name='EoC_V2_Boss_Mat', vascular_img=None, lunar_disguise=1.0):
    """
    V2 Upgraded Anatomical Eyeball Shader (aligned to ref_02, ref_03 & official eoc_p1.png):
      - Uses custom 2K branching capillary texture (ZERO Voronoi marble cracks!)
      - `LUNAR_DISGUISE` Value node:
          * 1.0 = Matte hazy pale supermoon behind clouds (S02b)
          * 0.12 = Wet glistening eyeball exposed by flashlight beam (S04a / ref_02!)
          * 0.0 = Full horror bloodshot reveal with glowing glacial-blue iris (S04b / ref_03 / S06)
    """
    mat = bpy.data.materials.new(name)
    nt = mat.node_tree
    bsdf = nt.nodes.get('Principled BSDF')

    val_disguise = nt.nodes.new('ShaderNodeValue')
    val_disguise.name = 'LUNAR_DISGUISE'
    val_disguise.outputs[0].default_value = lunar_disguise

    inv_disguise = nt.nodes.new('ShaderNodeMath')
    inv_disguise.operation = 'SUBTRACT'
    inv_disguise.inputs[0].default_value = 1.0
    nt.links.new(val_disguise.outputs[0], inv_disguise.inputs[1])

    tc = nt.nodes.new('ShaderNodeTexCoord')
    sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(tc.outputs['Object'], sep.inputs['Vector'])

    # Radial distance from optical axis (-Y)
    x2 = nt.nodes.new('ShaderNodeMath'); x2.operation = 'MULTIPLY'
    z2 = nt.nodes.new('ShaderNodeMath'); z2.operation = 'MULTIPLY'
    nt.links.new(sep.outputs['X'], x2.inputs[0]); nt.links.new(sep.outputs['X'], x2.inputs[1])
    nt.links.new(sep.outputs['Z'], z2.inputs[0]); nt.links.new(sep.outputs['Z'], z2.inputs[1])
    r_sq = nt.nodes.new('ShaderNodeMath'); r_sq.operation = 'ADD'
    nt.links.new(x2.outputs['Value'], r_sq.inputs[0]); nt.links.new(z2.outputs['Value'], r_sq.inputs[1])
    r_xz = nt.nodes.new('ShaderNodeMath'); r_xz.operation = 'SQRT'
    nt.links.new(r_sq.outputs['Value'], r_xz.inputs[0])

    front_mask = nt.nodes.new('ShaderNodeMapRange')
    front_mask.clamp = True
    front_mask.inputs['From Min'].default_value = -0.35
    front_mask.inputs['From Max'].default_value = -0.55
    front_mask.inputs['To Min'].default_value = 0.0
    front_mask.inputs['To Max'].default_value = 1.0
    nt.links.new(sep.outputs['Y'], front_mask.inputs['Value'])

    iris_rad_mask = nt.nodes.new('ShaderNodeMapRange')
    iris_rad_mask.clamp = True
    iris_rad_mask.inputs['From Min'].default_value = 0.445
    iris_rad_mask.inputs['From Max'].default_value = 0.48
    iris_rad_mask.inputs['To Min'].default_value = 1.0
    iris_rad_mask.inputs['To Max'].default_value = 0.0
    nt.links.new(r_xz.outputs['Value'], iris_rad_mask.inputs['Value'])

    is_iris = nt.nodes.new('ShaderNodeMath'); is_iris.operation = 'MULTIPLY'
    nt.links.new(iris_rad_mask.outputs['Result'], is_iris.inputs[0])
    nt.links.new(front_mask.outputs['Result'], is_iris.inputs[1])

    # --- A. IRIS (glacial blue outer fibers + subtle dark olive-teal inner ring matching ref_03 & eoc_p1.png) ---
    ang = nt.nodes.new('ShaderNodeMath'); ang.operation = 'ARCTAN2'
    nt.links.new(sep.outputs['Z'], ang.inputs[0]); nt.links.new(sep.outputs['X'], ang.inputs[1])
    comb = nt.nodes.new('ShaderNodeCombineXYZ')
    ang_sc = nt.nodes.new('ShaderNodeMath'); ang_sc.operation = 'MULTIPLY'; ang_sc.inputs[1].default_value = 16.0
    nt.links.new(ang.outputs['Value'], ang_sc.inputs[0]); nt.links.new(ang_sc.outputs['Value'], comb.inputs['X'])
    rad_sc = nt.nodes.new('ShaderNodeMath'); rad_sc.operation = 'MULTIPLY'; rad_sc.inputs[1].default_value = 4.5
    nt.links.new(r_xz.outputs['Value'], rad_sc.inputs[0]); nt.links.new(rad_sc.outputs['Value'], comb.inputs['Y'])

    fiber_noise = nt.nodes.new('ShaderNodeTexNoise')
    fiber_noise.inputs['Scale'].default_value = 3.0
    fiber_noise.inputs['Detail'].default_value = 12.0
    fiber_noise.inputs['Roughness'].default_value = 0.72
    nt.links.new(comb.outputs['Vector'], fiber_noise.inputs['Vector'])

    r_iris_u = nt.nodes.new('ShaderNodeMapRange'); r_iris_u.clamp = True
    r_iris_u.inputs['From Min'].default_value = 0.0; r_iris_u.inputs['From Max'].default_value = 0.48
    nt.links.new(r_xz.outputs['Value'], r_iris_u.inputs['Value'])

    iris_ramp = nt.nodes.new('ShaderNodeValToRGB')
    el = iris_ramp.color_ramp.elements
    el[0].position = 0.0; el[0].color = hex_rgba('#010203')
    el[1].position = 0.35; el[1].color = hex_rgba('#010203')
    e2 = iris_ramp.color_ramp.elements.new(0.41); e2.color = hex_rgba('#294940')  # dark olive-teal inner ring (eoc_p1)
    e3 = iris_ramp.color_ramp.elements.new(0.58); e3.color = hex_rgba('#63c2e0')  # piercing glacial blue (ref_03)
    e4 = iris_ramp.color_ramp.elements.new(0.84); e4.color = hex_rgba('#194e6b')
    e5 = iris_ramp.color_ramp.elements.new(0.96); e5.color = hex_rgba('#06151f')
    nt.links.new(r_iris_u.outputs['Result'], iris_ramp.inputs['Fac'])

    fiber_ramp = nt.nodes.new('ShaderNodeValToRGB')
    fiber_ramp.color_ramp.elements[0].position = 0.25; fiber_ramp.color_ramp.elements[0].color = hex_rgba('#314f61')
    fiber_ramp.color_ramp.elements[1].position = 0.78; fiber_ramp.color_ramp.elements[1].color = hex_rgba('#ffffff')
    nt.links.new(fiber_noise.outputs['Fac'], fiber_ramp.inputs['Fac'])

    iris_col = nt.nodes.new('ShaderNodeMix'); iris_col.data_type = 'RGBA'; iris_col.blend_type = 'MULTIPLY'
    iris_col.inputs['Factor'].default_value = 0.72
    nt.links.new(iris_ramp.outputs['Color'], iris_col.inputs[6])
    nt.links.new(fiber_ramp.outputs['Color'], iris_col.inputs[7])

    # --- B. SCLERA (2K Organic Branching Veins + Pale Moon-Compatible Base + Bruised Crimson Rear Flesh!) ---
    tex_vasc = nt.nodes.new('ShaderNodeTexImage')
    if vascular_img is not None:
        tex_vasc.image = vascular_img
    tex_vasc.extension = 'REPEAT'
    nt.links.new(tc.outputs['UV'], tex_vasc.inputs['Vector'])

    sep_vasc = nt.nodes.new('ShaderNodeSeparateColor')
    nt.links.new(tex_vasc.outputs['Color'], sep_vasc.inputs['Color'])

    # Subtle pale lunar mottling (reads like faint lunar maria when disguised, biological sclera when lit!)
    n_mottle = nt.nodes.new('ShaderNodeTexNoise')
    n_mottle.inputs['Scale'].default_value = 3.8
    n_mottle.inputs['Detail'].default_value = 9.0
    n_mottle.inputs['Roughness'].default_value = 0.62
    nt.links.new(tc.outputs['Object'], n_mottle.inputs['Vector'])

    base_sclera = nt.nodes.new('ShaderNodeValToRGB')
    base_sclera.color_ramp.elements[0].position = 0.25; base_sclera.color_ramp.elements[0].color = hex_rgba('#9fa5a8')
    base_sclera.color_ramp.elements[1].position = 0.76; base_sclera.color_ramp.elements[1].color = hex_rgba('#dadad6')
    nt.links.new(n_mottle.outputs['Fac'], base_sclera.inputs['Fac'])

    # Uncanny blood-vein retention curve:
    # Even at lunar_disguise=1.0 (S02b first glance), dark crimson veins (0.58) & bruised flesh rim (0.42)
    # remain hauntingly etched across the pale low moon so viewers IMMEDIATELY sense "that's NOT the moon!"
    flesh_gain = nt.nodes.new('ShaderNodeMapRange'); flesh_gain.clamp = True
    flesh_gain.inputs['From Min'].default_value = 0.0; flesh_gain.inputs['From Max'].default_value = 1.0
    flesh_gain.inputs['To Min'].default_value = 1.0; flesh_gain.inputs['To Max'].default_value = 0.42
    nt.links.new(val_disguise.outputs[0], flesh_gain.inputs['Value'])

    flesh_fac = nt.nodes.new('ShaderNodeMath'); flesh_fac.operation = 'MULTIPLY'
    nt.links.new(sep_vasc.outputs['Green'], flesh_fac.inputs[0])
    nt.links.new(flesh_gain.outputs['Result'], flesh_fac.inputs[1])

    # Two-stage realistic bruised flesh color ramp (pale sclera -> vivid bruised crimson-pink -> raw wet arterial meat!)
    # Calibrated brighter in linear RGB so crimson survives 44m of blue-teal Pacific Northwest night mist!
    flesh_ramp = nt.nodes.new('ShaderNodeValToRGB')
    fe = flesh_ramp.color_ramp.elements
    fe[0].position = 0.0; fe[0].color = hex_rgba('#d2d4d2')
    fe[1].position = 0.85; fe[1].color = hex_rgba('#750a10')
    fe_mid = flesh_ramp.color_ramp.elements.new(0.32); fe_mid.color = hex_rgba('#ba484a')
    fe_deep = flesh_ramp.color_ramp.elements.new(0.60); fe_deep.color = hex_rgba('#94141c')
    nt.links.new(flesh_fac.outputs['Value'], flesh_ramp.inputs['Fac'])

    mix_flesh = nt.nodes.new('ShaderNodeMix'); mix_flesh.data_type = 'RGBA'
    nt.links.new(flesh_fac.outputs['Value'], mix_flesh.inputs['Factor'])
    nt.links.new(base_sclera.outputs['Color'], mix_flesh.inputs[6])
    nt.links.new(flesh_ramp.outputs['Color'], mix_flesh.inputs[7])

    vein_gain = nt.nodes.new('ShaderNodeMapRange'); vein_gain.clamp = True
    vein_gain.inputs['From Min'].default_value = 0.0; vein_gain.inputs['From Max'].default_value = 1.0
    vein_gain.inputs['To Min'].default_value = 1.0; vein_gain.inputs['To Max'].default_value = 0.64
    nt.links.new(val_disguise.outputs[0], vein_gain.inputs['Value'])

    vein_fac = nt.nodes.new('ShaderNodeMath'); vein_fac.operation = 'MULTIPLY'
    nt.links.new(sep_vasc.outputs['Red'], vein_fac.inputs[0])
    nt.links.new(vein_gain.outputs['Result'], vein_fac.inputs[1])

    sclera_col = nt.nodes.new('ShaderNodeMix'); sclera_col.data_type = 'RGBA'
    nt.links.new(vein_fac.outputs['Value'], sclera_col.inputs['Factor'])
    nt.links.new(mix_flesh.outputs[2], sclera_col.inputs[6])
    sclera_col.inputs[7].default_value = hex_rgba('#a30810')

    final_col = nt.nodes.new('ShaderNodeMix'); final_col.data_type = 'RGBA'
    nt.links.new(is_iris.outputs['Value'], final_col.inputs['Factor'])
    nt.links.new(sclera_col.outputs[2], final_col.inputs[6])
    nt.links.new(iris_col.outputs[2], final_col.inputs[7])
    nt.links.new(final_col.outputs[2], bsdf.inputs['Base Color'])

    # Emission: CRITICAL FIX — drive disguised lunar glow from `sclera_col` (tinted cool pale moonlight)
    # instead of flat white! That keeps eerie dark-crimson veins & bruised flesh clearly etched on the glowing moon!
    lw = nt.nodes.new('ShaderNodeLayerWeight')
    lw.inputs['Blend'].default_value = 0.35
    limb_fade = nt.nodes.new('ShaderNodeMapRange'); limb_fade.clamp = True
    limb_fade.inputs['From Min'].default_value = 0.0; limb_fade.inputs['From Max'].default_value = 0.92
    limb_fade.inputs['To Min'].default_value = 1.0; limb_fade.inputs['To Max'].default_value = 0.38
    nt.links.new(lw.outputs['Facing'], limb_fade.inputs['Value'])

    lunar_tinted = nt.nodes.new('ShaderNodeMix'); lunar_tinted.data_type = 'RGBA'; lunar_tinted.blend_type = 'MULTIPLY'
    lunar_tinted.inputs['Factor'].default_value = 0.85
    nt.links.new(sclera_col.outputs[2], lunar_tinted.inputs[6])
    lunar_tinted.inputs[7].default_value = hex_rgba('#d4dfe6')

    moon_emit_col = nt.nodes.new('ShaderNodeMix'); moon_emit_col.data_type = 'RGBA'
    nt.links.new(val_disguise.outputs[0], moon_emit_col.inputs['Factor'])
    nt.links.new(iris_col.outputs[2], moon_emit_col.inputs[6])
    nt.links.new(lunar_tinted.outputs[2], moon_emit_col.inputs[7])

    emit_str_raw = nt.nodes.new('ShaderNodeMath'); emit_str_raw.operation = 'MULTIPLY'; emit_str_raw.inputs[1].default_value = 0.44
    nt.links.new(val_disguise.outputs[0], emit_str_raw.inputs[0])
    emit_str_disg = nt.nodes.new('ShaderNodeMath'); emit_str_disg.operation = 'MULTIPLY'
    nt.links.new(emit_str_raw.outputs['Value'], emit_str_disg.inputs[0])
    nt.links.new(limb_fade.outputs['Result'], emit_str_disg.inputs[1])

    iris_em_only = nt.nodes.new('ShaderNodeMath'); iris_em_only.operation = 'MULTIPLY'
    nt.links.new(is_iris.outputs['Value'], iris_em_only.inputs[0])
    nt.links.new(inv_disguise.outputs['Value'], iris_em_only.inputs[1])
    iris_em_scaled = nt.nodes.new('ShaderNodeMath'); iris_em_scaled.operation = 'MULTIPLY'; iris_em_scaled.inputs[1].default_value = 0.48
    nt.links.new(iris_em_only.outputs['Value'], iris_em_scaled.inputs[0])

    emit_total = nt.nodes.new('ShaderNodeMath'); emit_total.operation = 'ADD'
    nt.links.new(emit_str_disg.outputs['Value'], emit_total.inputs[0])
    nt.links.new(iris_em_scaled.outputs['Value'], emit_total.inputs[1])

    nt.links.new(moon_emit_col.outputs[2], bsdf.inputs['Emission Color'])
    nt.links.new(emit_total.outputs['Value'], bsdf.inputs['Emission Strength'])

    # Roughness & Wet Corneal Coat: matte lunar stone (disguise=1.0) -> wet damp biological mucosa (NOT chrome mirror!)
    r_map = nt.nodes.new('ShaderNodeMapRange'); r_map.clamp = True
    r_map.inputs['From Min'].default_value = 0.0; r_map.inputs['From Max'].default_value = 1.0
    r_map.inputs['To Min'].default_value = 0.28; r_map.inputs['To Max'].default_value = 0.86
    nt.links.new(val_disguise.outputs[0], r_map.inputs['Value'])
    nt.links.new(r_map.outputs['Result'], bsdf.inputs['Roughness'])

    if 'Coat Weight' in bsdf.inputs:
        c_map = nt.nodes.new('ShaderNodeMapRange'); c_map.clamp = True
        c_map.inputs['From Min'].default_value = 0.0; c_map.inputs['From Max'].default_value = 1.0
        c_map.inputs['To Min'].default_value = 1.0; c_map.inputs['To Max'].default_value = 0.02
        nt.links.new(val_disguise.outputs[0], c_map.inputs['Value'])
        nt.links.new(c_map.outputs['Result'], bsdf.inputs['Coat Weight'])
        bsdf.inputs['Coat Roughness'].default_value = 0.065

    if 'Subsurface Weight' in bsdf.inputs:
        bsdf.inputs['Subsurface Weight'].default_value = 0.36
        if 'Subsurface Scale' in bsdf.inputs:
            bsdf.inputs['Subsurface Scale'].default_value = 0.22
        if 'Subsurface Radius' in bsdf.inputs:
            bsdf.inputs['Subsurface Radius'].default_value = (1.0, 0.14, 0.09)

    # Raised biological micro-bump + vascular relief (gives ref_02 glistening organic glare under flashlight!)
    bump_str = nt.nodes.new('ShaderNodeMapRange'); bump_str.clamp = True
    bump_str.inputs['From Min'].default_value = 0.0; bump_str.inputs['From Max'].default_value = 1.0
    bump_str.inputs['To Min'].default_value = 0.65; bump_str.inputs['To Max'].default_value = 0.06
    nt.links.new(val_disguise.outputs[0], bump_str.inputs['Value'])

    bump = nt.nodes.new('ShaderNodeBump')
    bump.inputs['Distance'].default_value = 0.055
    nt.links.new(bump_str.outputs['Result'], bump.inputs['Strength'])
    nt.links.new(sep_vasc.outputs['Blue'], bump.inputs['Height'])
    nt.links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])
    return mat


def build_uv_aligned_eyeball_mesh(name, u_segs=84, v_segs=52):
    """
    Build clean spherical eyeball mesh with explicit pole-aligned UVs:
      - v = 0 -> +Y rear optic nerve pole
      - v = 1 -> -Y front optical axis (corneal bulge + iris)
      - u in [0, 1] -> azimuth around optical axis (zero pinching on visible sclera!)
    """
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new('UVMap')

    grid = []
    for iv in range(v_segs + 1):
        v_param = iv / v_segs
        theta = v_param * math.pi  # 0 at +Y rear, pi at -Y front
        y_base = math.cos(theta)
        r_ring = math.sin(theta)
        row = []
        for iu in range(u_segs + 1):
            u_param = iu / u_segs
            phi = u_param * 2.0 * math.pi
            x = r_ring * math.cos(phi)
            z = r_ring * math.sin(phi)
            y = y_base
            r_xz = math.hypot(x, z)
            if y < -0.5 and r_xz < 0.46:
                u_cornea = max(0.0, 1.0 - (r_xz / 0.46) ** 2)
                y -= 0.055 * u_cornea
            else:
                lump = 1.0 + 0.006 * math.sin(x * 6.0 + y * 5.0)
                x *= lump; y *= lump; z *= lump
            row.append(bm.verts.new((x, y, z)))
        grid.append(row)

    for iv in range(v_segs):
        v0 = iv / v_segs
        v1 = (iv + 1) / v_segs
        for iu in range(u_segs):
            u0 = iu / u_segs
            u1 = (iu + 1) / u_segs
            va, vb, vc, vd = grid[iv][iu], grid[iv][iu + 1], grid[iv + 1][iu + 1], grid[iv + 1][iu]
            try:
                f = bm.faces.new((va, vb, vc, vd))
                uvs = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
                for loop, uv in zip(f.loops, uvs):
                    loop[uv_layer].uv = uv
            except ValueError:
                pass

    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-5)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    return mesh


def build_tendril_bundle_mesh(name, count, rng_seed, theta_range, len_range, rad_range, droop=0.22):
    rng = random.Random(rng_seed)
    bm_t = bmesh.new()
    for _ in range(count):
        phi = rng.uniform(0, 2 * math.pi)
        theta = rng.uniform(*theta_range)
        rx = math.sin(theta) * math.cos(phi) * 0.90
        rz = math.sin(theta) * math.sin(phi) * 0.90
        ry = math.cos(theta) * 0.86
        length = rng.uniform(*len_range)
        r_root = rng.uniform(*rad_range)
        n_steps, n_sides = 14, 8
        wf, wa, ph = rng.uniform(1.8, 3.2), rng.uniform(0.16, 0.34), rng.uniform(0, 6.28)
        splay = rng.uniform(0.25, 0.65)
        pts, rads = [], []
        for s in range(n_steps + 1):
            t = s / n_steps
            pts.append(Vector((
                rx * (1 + splay * t) + math.sin(t * wf * math.pi + ph) * wa * t,
                ry + length * t,
                rz * (1 + splay * t) + math.cos(t * wf * math.pi + ph * 0.7) * wa * 0.7 * t - droop * (t ** 1.5),
            )))
            rads.append(max(0.006, r_root * ((1 - t) ** 0.80)))
        rings = []
        for i, p in enumerate(pts):
            tang = (pts[min(i + 1, n_steps)] - pts[max(i - 1, 0)]).normalized()
            up = Vector((0, 0, 1)) if abs(tang.z) < 0.95 else Vector((1, 0, 0))
            s1 = tang.cross(up).normalized()
            s2 = tang.cross(s1).normalized()
            rings.append([bm_t.verts.new(p + (s1 * math.cos(2 * math.pi * k / n_sides) +
                                              s2 * math.sin(2 * math.pi * k / n_sides)) * rads[i])
                          for k in range(n_sides)])
        for i in range(n_steps):
            for k in range(n_sides):
                kn = (k + 1) % n_sides
                bm_t.faces.new((rings[i][k], rings[i][kn], rings[i + 1][kn], rings[i + 1][k]))
        bm_t.faces.new(rings[-1])
    mesh_t = bpy.data.meshes.new(name)
    bm_t.to_mesh(mesh_t)
    bm_t.free()
    return mesh_t


def build_eoc_v2_phase1(name, radius, mat_eye, mat_flesh, col):
    """Build clean spherical Phase 1 Eye with main unfurlable tendrils + subtle S04a peeking filaments."""
    root = bpy.data.objects.new(name, None)
    link_obj(root, col)

    mesh_e = build_uv_aligned_eyeball_mesh(name + '_EyeballMesh')
    obj_e = bpy.data.objects.new(name + '_Eyeball', mesh_e)
    obj_e.data.materials.append(mat_eye)
    set_smooth(obj_e)
    obj_e.parent = root
    link_obj(obj_e, col)

    # 1. Main 20 rear optic nerve tendrils (tucked in S02, unfurl 0.12->1.0 in S04b!)
    mesh_t = build_tendril_bundle_mesh(
        name + '_TendrilsMesh', count=20, rng_seed=77,
        theta_range=(0.08, 0.52), len_range=(1.3, 2.5), rad_range=(0.08, 0.14), droop=0.22
    )
    obj_t = bpy.data.objects.new(name + '_Tendrils', mesh_t)
    obj_t.data.materials.append(mat_flesh)
    set_smooth(obj_t)
    obj_t.parent = root
    link_obj(obj_t, col)

    # 2. Three eerie sinuous dark-crimson whisper-tendrils drooping cleanly outside the 7:00–8:00 lower-left rim
    #    against the open misty sky (subtle hook in S02b -> twitch & clearly visible in S04a, exact ref_02!)
    bm_p = bmesh.new()
    for origin_loc, dir_vec, length, r_root in [
        (Vector((0.02, 0.78, -0.50)), Vector((0.04, 0.72, -0.78)), 1.05, 0.052),
        (Vector((-0.24, 0.62, -0.68)), Vector((-0.18, 0.60, -0.84)), 0.96, 0.046),
        (Vector((-0.44, 0.36, -0.76)), Vector((-0.28, 0.38, -0.90)), 0.78, 0.036),
    ]:
        pts, rads = [], []
        n_steps, n_sides = 16, 7
        d = dir_vec.normalized()
        for s in range(n_steps + 1):
            t = s / n_steps
            wob = Vector((math.sin(t * 5.6 + r_root * 30) * 0.10 * t, math.cos(t * 4.4) * 0.07 * t, 0.0))
            pts.append(origin_loc + d * (length * t) + wob)
            rads.append(max(0.005, r_root * ((1.0 - t) ** 0.80)))
        rings = []
        for i, p in enumerate(pts):
            tang = (pts[min(i + 1, n_steps)] - pts[max(i - 1, 0)]).normalized()
            up = Vector((0, 0, 1)) if abs(tang.z) < 0.95 else Vector((1, 0, 0))
            s1 = tang.cross(up).normalized()
            s2 = tang.cross(s1).normalized()
            rings.append([bm_p.verts.new(p + (s1 * math.cos(2 * math.pi * k / n_sides) +
                                              s2 * math.sin(2 * math.pi * k / n_sides)) * rads[i])
                          for k in range(n_sides)])
        for i in range(n_steps):
            for k in range(n_sides):
                kn = (k + 1) % n_sides
                bm_p.faces.new((rings[i][k], rings[i][kn], rings[i + 1][kn], rings[i + 1][k]))
        bm_p.faces.new(rings[-1])
    mesh_p = bpy.data.meshes.new(name + '_PeekTendrilsMesh')
    bm_p.to_mesh(mesh_p)
    bm_p.free()
    obj_p = bpy.data.objects.new(name + '_PeekTendrils', mesh_p)
    obj_p.data.materials.append(mat_flesh)
    set_smooth(obj_p)
    obj_p.parent = root
    link_obj(obj_p, col)

    root.scale = (radius, radius, radius)
    return root, obj_t, obj_p


def aim_obj_at(obj, target, track='-Z', up='Y'):
    direction = Vector(target) - obj.location
    obj.rotation_mode = 'XYZ'
    obj.rotation_euler = direction.to_track_quat(track, up).to_euler('XYZ')


def add_clamped_spot(name, energy, color, loc, target, spot_deg=24.0, spot_blend=0.55,
                     soft_size=0.08, falloff_smooth=0.90, col=None, parent=None):
    """Spotlight with Cycles LightFalloff Smooth clamp (ld.energy = 1.0 so LightFalloff sets exact Watts)."""
    ld = bpy.data.lights.new(name, type='SPOT')
    ld.energy = 1.0
    rgba = hex_rgba(color)
    ld.color = (rgba[0], rgba[1], rgba[2])
    ld.spot_size = math.radians(spot_deg)
    ld.spot_blend = spot_blend
    ld.shadow_soft_size = soft_size

    if hasattr(ld, 'use_nodes'):
        ld.use_nodes = True
    nt = ld.node_tree
    em = None
    for n in nt.nodes:
        if n.type == 'EMISSION':
            em = n
            break
    if em:
        em.inputs['Color'].default_value = rgba
        lf = nt.nodes.new('ShaderNodeLightFalloff')
        lf.inputs['Strength'].default_value = energy
        lf.inputs['Smooth'].default_value = falloff_smooth
        nt.links.new(lf.outputs['Quadratic'], em.inputs['Strength'])

    obj = bpy.data.objects.new(name, ld)
    obj.location = loc
    if parent:
        obj.parent = parent
    if target is not None:
        aim_obj_at(obj, target, track='-Z', up='Y')
    link_obj(obj, col)
    return obj


def set_spot_falloff(spot_obj, strength, smooth):
    for n in spot_obj.data.node_tree.nodes:
        if n.type == 'LIGHT_FALLOFF':
            n.inputs['Strength'].default_value = strength
            n.inputs['Smooth'].default_value = smooth


def add_light(name, kind, energy, color, loc, target=None, size=1.0, col=None):
    ld = bpy.data.lights.new(name, type=kind)
    ld.energy = energy
    rgba = hex_rgba(color)
    ld.color = (rgba[0], rgba[1], rgba[2])
    if kind == 'SUN':
        ld.angle = math.radians(size)
    elif kind == 'POINT':
        ld.shadow_soft_size = size
    obj = bpy.data.objects.new(name, ld)
    obj.location = loc
    if target is not None:
        aim_obj_at(obj, target, track='-Z', up='Y')
    link_obj(obj, col)
    return obj


def make_cloud_plane(name, width, height, loc, aim_target, mat, col):
    bm_c = bmesh.new()
    bmesh.ops.create_grid(bm_c, x_segments=1, y_segments=1, size=0.5)
    bm_c.loops.layers.uv.verify()
    uv_layer = bm_c.loops.layers.uv.active
    for f in bm_c.faces:
        for l in f.loops:
            l[uv_layer].uv = (l.vert.co.x + 0.5, l.vert.co.y + 0.5)
    for v in bm_c.verts:
        v.co = Vector((v.co.x * width, v.co.y * height, 0.0))
    cm = bpy.data.meshes.new(name + 'Mesh')
    bm_c.to_mesh(cm)
    bm_c.free()
    co = bpy.data.objects.new(name, cm)
    co.location = loc
    # Orient plane normal (+Z) directly toward camera so wispy clouds face the viewer cleanly!
    aim_obj_at(co, aim_target, track='Z', up='Y')
    co.data.materials.append(mat)
    link_obj(co, col)
    return co


def main():
    t0 = time.time()
    clear_scene()
    scene = bpy.context.scene
    configure_cycles_gpu(scene, width=1920, height=1080, samples=72)
    make_night_world(scene)

    col_terrain = ensure_col('01_Terrain_Road')
    col_trees = ensure_col('02_Forest_FirTrees')
    col_foliage = ensure_col('03_Undergrowth_Ferns')
    col_struct = ensure_col('04_Bridge_Cabin_Pole')
    col_lights = ensure_col('05_Lighting_Fog_Cams')
    col_boss = ensure_col('06_EyeOfCthulhu')

    # --- Materials (ALL 2K CC0 PBR + custom 2K branching vascular Eye maps!) ---
    mat_terrain = make_wet_forest_terrain_mat()
    mat_plank_light = make_cc0_pbr_mat('BridgePlanks_CC0', 'brown_planks_09', scale=(0.45, 0.45, 0.45),
                                       rough_mult=0.88, color_mult=(0.70, 0.56, 0.43), normal_strength=1.30)
    mat_timber_dark = make_cc0_pbr_mat('TimberDark_CC0', 'dark_wooden_planks', scale=(0.42, 0.42, 0.42),
                                       rough_mult=0.90, color_mult=(0.50, 0.40, 0.31), normal_strength=1.30)
    mat_cabin_wood = make_cc0_pbr_mat('CabinLogs_CC0', 'pine_bark', scale=(0.55, 0.55, 0.55),
                                      rough_mult=0.90, color_mult=(0.36, 0.33, 0.29), normal_strength=1.25)
    mat_roof = make_cc0_pbr_mat('CabinRoof_CC0', 'rusty_corrugated_iron', scale=(0.65, 0.65, 0.65),
                                rough_mult=0.78, color_mult=(0.42, 0.46, 0.50), metallic=0.55, normal_strength=1.1)
    mat_rust = make_cc0_pbr_mat('RustedSteel_CC0', 'rusty_metal_02', scale=(0.8, 0.8, 0.8),
                                rough_mult=0.82, color_mult=(0.48, 0.45, 0.42), metallic=0.78, normal_strength=1.0)
    mat_char = bpy.data.materials.new('TorchCharHead')
    mat_char.node_tree.nodes.get('Principled BSDF').inputs['Base Color'].default_value = hex_rgba('#14100d')
    mat_char.node_tree.nodes.get('Principled BSDF').inputs['Roughness'].default_value = 0.92

    mat_warm_interior = make_emissive_mat('CabinWarmInterior', '#ff8c26', strength=4.2)
    mat_warm_porch = make_emissive_mat('CabinWarmPorchBulb', '#ff8c26', strength=1.8)
    mat_lamp_cold = make_emissive_mat('FloodlightBulb', '#d0f2ec', strength=2.0)

    mat_cloud_0 = make_cloud_wisp_mat('NightCloudWisp_0', seed_offset=(0.0, 0.0, 0.0), max_alpha=0.64)
    mat_cloud_1 = make_cloud_wisp_mat('NightCloudWisp_1', seed_offset=(2.4, 1.1, 0.5), max_alpha=0.56)

    vascular_img = generate_eoc_vascular_textures()
    mat_eoc_boss = make_eoc_v2_disguisable_mat('EoC_V2_Boss_Mat', vascular_img=vascular_img, lunar_disguise=1.0)
    mat_flesh = bpy.data.materials.new('EoC_Flesh_Wet')
    fb = mat_flesh.node_tree.nodes.get('Principled BSDF')
    fb.inputs['Base Color'].default_value = hex_rgba('#8a0f18')
    fb.inputs['Emission Color'].default_value = hex_rgba('#4a080e')
    fb.inputs['Emission Strength'].default_value = 0.14
    fb.inputs['Roughness'].default_value = 0.24
    if 'Coat Weight' in fb.inputs:
        fb.inputs['Coat Weight'].default_value = 0.90

    mat_pine_bark = make_cc0_pbr_mat('PNW_FirBark_CC0', 'pine_bark', scale=(1.1, 1.1, 0.55),
                                     rough_mult=0.92, color_mult=(0.48, 0.45, 0.41), normal_strength=1.9)

    # Key camera & moon coordinates (shared for accurate 3D sightline forest & cloud placement!)
    cam_y = 4.4
    cam_x = road_center_x(cam_y)
    cam_z = terrain_height(cam_x, cam_y) + 1.52

    cam2_y = 27.5
    cam2_x = road_center_x(cam2_y)
    cam2_z = terrain_height(cam2_x, cam2_y) + 1.45
    cam2_pos = Vector((cam2_x, cam2_y, cam2_z))

    # Giant "Moon" position: 100% above top frame edge in S02a, monumental (~44% frame height!) in S02b/S04a!
    moon_pos = Vector((-0.6, 52.0, 38.5))

    # --- Build Master Environment ---
    build_terrain(col_terrain, mat_terrain)
    populate_photoreal_forest_and_undergrowth(col_trees, col_foliage, mat_pine_bark, moon_pos, cam2_pos)
    bridge_root = build_wooden_skybridge_140m(col_struct, mat_plank_light, mat_timber_dark, mat_char)
    porch_loc, side_win_loc, flood_loc = build_ranger_cabin_and_pole(
        col_struct, mat_cabin_wood, mat_timber_dark, mat_roof, mat_rust,
        mat_warm_interior, mat_warm_porch, mat_lamp_cold
    )

    # Enlarged Volumetric Fog Domain (Z in [-12, +96], Anisotropy=0.22 for crisp flashlight Tyndall cones!)
    bm_fog = bmesh.new()
    bmesh.ops.create_cube(bm_fog, size=1.0)
    mesh_fog = bpy.data.meshes.new('MistDomainMesh')
    bm_fog.to_mesh(mesh_fog)
    bm_fog.free()
    fog_obj = bpy.data.objects.new('ValleyMistDomain', mesh_fog)
    fog_obj.location = (0.0, 52.0, 42.0)
    fog_obj.scale = (180.0, 165.0, 108.0)
    fog_obj.data.materials.append(make_fog_material(density=0.0175, anisotropy=0.22))
    link_obj(fog_obj, col_lights)

    # --- Build Oblique Blood-Veined "Fake Moon" (EoC Phase 1) + Front & Rear Cloud Shroud ---
    # Anatomical self-occlusion solution:
    #   - Eyeball stays consistently angled at ~80° oblique (iris hidden past far-right rim, rear +Y flesh tucked behind
    #     15.2m sphere silhouette at 100° & shrouded by dark rear cloud veil `CloudVeil_Back`!)
    #   - Main 20 rear tendrils sit naturally behind the orb (scale=0.52) ready to burst out of clouds during S04b turn!
    #   - 3 thin whisper-tendrils droop subtly off the 7:00–8:00 lower-left rim as a haunting visual hook!
    eoc_p1, eoc_tendrils, eoc_peek = build_eoc_v2_phase1(
        'EoC_Phase1', radius=7.6, mat_eye=mat_eoc_boss, mat_flesh=mat_flesh, col=col_boss
    )
    eoc_p1.location = moon_pos
    eoc_tendrils.scale = (0.50, 0.45, 0.50)
    eoc_peek.scale = (0.85, 0.85, 0.85)

    # 2 foreground drifting clouds across the moon face + 1 dark storm-cloud shroud behind the left-rear flesh/tendrils!
    c0_pos = cam2_pos.lerp(moon_pos, 0.66) + Vector((-1.6, 0.0, -0.8))
    c1_pos = cam2_pos.lerp(moon_pos, 0.77) + Vector((2.2, 0.0, 1.4))
    c_back_pos = cam2_pos.lerp(moon_pos, 1.08) + Vector((-6.0, 2.0, -1.5))
    mat_cloud_back = make_cloud_wisp_mat('NightCloudBackShroud', seed_offset=(4.7, 2.3, 1.1), max_alpha=0.82)
    make_cloud_plane('CloudVeil_0', width=28.0, height=13.5, loc=c0_pos, aim_target=cam2_pos, mat=mat_cloud_0, col=col_lights)
    make_cloud_plane('CloudVeil_1', width=34.0, height=15.0, loc=c1_pos, aim_target=cam2_pos, mat=mat_cloud_1, col=col_lights)
    make_cloud_plane('CloudVeil_Back', width=44.0, height=26.0, loc=c_back_pos, aim_target=cam2_pos, mat=mat_cloud_back, col=col_lights)

    # --- Cameras & Lighting ---
    cam_data = bpy.data.cameras.new('BODYCAM_02')
    cam_data.lens = 22.0  # V2 Storyboard locked 22mm wide bodycam!
    cam_data.clip_start = 0.08
    cam_data.clip_end = 500.0
    cam_data.dof.use_dof = False
    cam = bpy.data.objects.new('BODYCAM_02', cam_data)
    cam.location = (cam_x, cam_y, cam_z)
    aim_obj_at(cam, (road_center_x(16.0) + 0.10, 16.0, 2.55), track='-Z', up='Y')
    link_obj(cam, col_lights)
    scene.camera = cam

    c4_data = bpy.data.cameras.new('CAM_04_Watchtower')
    c4_data.lens = 24.0
    c4_data.clip_end = 500.0
    cam4 = bpy.data.objects.new('CAM_04_Watchtower', c4_data)
    cam4.location = (-6.2, 7.5, 10.2)
    aim_obj_at(cam4, (2.5, 23.0, 4.2), track='-Z', up='Y')
    link_obj(cam4, col_lights)

    # Consistent oblique 80° pose shared across S02b & S04a (zero sudden jump before S04b turn!):
    #   - Far-RIGHT rim: razor-thin whisper of glacial-blue iris
    #   - Lower-LEFT/CENTER face: eerie dark-crimson branching veins & bruised flesh edge (clearly visible, never blank white!)
    #   - Rear +Y 20 tendrils: physically occluded behind the 15.2m orb & dark rear cloud shroud until S04b bursts forward!
    aim_dir = (cam2_pos - eoc_p1.location).normalized()
    base_q = aim_dir.to_track_quat('-Y', 'Z')
    oblique_q = base_q @ Euler((math.radians(22.0), math.radians(-10.0), math.radians(80.0)), 'XYZ').to_quaternion()
    eoc_p1.rotation_mode = 'XYZ'
    eoc_p1.rotation_euler = oblique_q.to_euler('XYZ')

    # Ambient PNW Moonlight (rich legible dark PNW night bark & misty conifer depth!)
    moon_sun = add_light('PNW_MoonlightSun', 'SUN', energy=1.15, color='#88b4cc',
                         loc=moon_pos, target=(0.0, 14.0, 0.0), size=9.0, col=col_lights)

    # Subtle warm amber spill around distant right-midground cabin window (exact ref_01 restraint!)
    add_light('CabinWindowSpill', 'POINT', energy=36.0, color='#ff8b26',
              loc=side_win_loc, size=0.45, col=col_lights)
    add_light('CabinPorchSpill', 'POINT', energy=18.0, color='#ff8b26',
              loc=porch_loc, size=0.35, col=col_lights)

    # Watchtower security floodlight (subtle in S02, bright in S06!)
    add_clamped_spot('SecurityFloodSpot', energy=900.0, color='#bce6e0',
                     loc=flood_loc, target=(2.0, 25.0, 1.0), spot_deg=56.0, spot_blend=0.55,
                     soft_size=0.25, falloff_smooth=2.5, col=col_lights)

    # --- S02a DUAL OFF-CAMERA VOLUMETRIC FLASHLIGHTS (EXACT ref_01 BEAMS!) ---
    # 1. Player's Lower-Left Warm-White Flashlight (5000K): golden shaft sweeping mist, ferns & wet puddles!
    p_torch_loc = Vector((cam_x - 0.62, cam_y + 0.48, cam_z - 0.42))
    player_hot = add_clamped_spot(
        'PlayerTorch_WarmHot', energy=9200.0, color='#ffe4be',
        loc=p_torch_loc, target=(road_center_x(11.0) - 0.15, 11.0, terrain_height(0, 11.0) + 0.55),
        spot_deg=17.5, spot_blend=0.76, soft_size=0.06, falloff_smooth=0.90, col=col_lights
    )
    player_spill = add_clamped_spot(
        'PlayerTorch_WarmSpill', energy=2500.0, color='#ffd8aa',
        loc=p_torch_loc, target=(road_center_x(8.2) - 0.05, 8.2, terrain_height(0, 8.2) + 0.10),
        spot_deg=50.0, spot_blend=0.88, soft_size=0.12, falloff_smooth=1.4, col=col_lights
    )

    # 2. Companion's Lower-Right Cold-White Tactical Flashlight (6500K): crisp diagonal shaft onto weathered wooden bridge!
    c_torch_loc = Vector((cam_x + 1.32, cam_y + 1.12, cam_z - 0.36))
    coll_hot = add_clamped_spot(
        'ColleagueTorch_ColdHot', energy=15500.0, color='#d2ecff',
        loc=c_torch_loc, target=(0.20, 16.0, bridge_root.location.z - 0.08),
        spot_deg=14.5, spot_blend=0.90, soft_size=0.08, falloff_smooth=1.6, col=col_lights
    )
    coll_spill = add_clamped_spot(
        'ColleagueTorch_ColdSpill', energy=4200.0, color='#b4dcf7',
        loc=c_torch_loc, target=(0.35, 16.0, bridge_root.location.z - 0.25),
        spot_deg=36.0, spot_blend=0.92, soft_size=0.14, falloff_smooth=2.4, col=col_lights
    )

    # Save master scene cleanly in S02 initial state before lookdev renders!
    bpy.ops.wm.save_as_mainfile(filepath=MASTER_BLEND)
    print(f"[SCENE] Saved master scene ({time.time() - t0:.1f}s) -> {MASTER_BLEND}")

    # ==========================================================================
    # LOOKDEV STILL A: S02a (0:04.8) — Wooden Skybridge Foreshadowing (ref_01 target)
    # ==========================================================================
    t1 = time.time()
    print("[S02a] Rendering S02a Wooden Skybridge Lookdev (ref_01 target)...")
    scene.render.filepath = os.path.join(S02_DIR, 's02a_bridge_raw.png')
    bpy.ops.render.render(write_still=True)
    print(f"[S02a] Done in {time.time() - t1:.1f}s")

    # ==========================================================================
    # LOOKDEV STILL B1: S02b (0:11.6) — Uncanny Blood-Veined Low Supermoon (retention hook!)
    # ==========================================================================
    t2 = time.time()
    print("[S02b-BloodMoon] Rendering S02b Uncanny Blood-Veined Moon Lookdev...")
    cam.location = cam2_pos
    aim_obj_at(cam, (moon_pos.x, moon_pos.y, moon_pos.z - 3.6), track='-Z', up='Y')

    # Move flashlights with walkers (companion pointing casually toward upper canopy, NOT hitting sphere yet)
    p2_loc = Vector((cam2_x - 0.80, cam2_y + 0.60, cam2_z - 0.50))
    player_hot.location = p2_loc
    player_spill.location = p2_loc
    aim_obj_at(player_hot, (cam2_x - 3.5, cam2_y + 14.0, cam2_z - 0.8), track='-Z', up='Y')
    aim_obj_at(player_spill, (cam2_x - 3.5, cam2_y + 14.0, cam2_z - 0.8), track='-Z', up='Y')

    c2_loc = Vector((cam2_x + 0.78, cam2_y + 0.62, cam2_z - 0.48))
    coll_hot.location = c2_loc
    coll_spill.location = c2_loc
    aim_obj_at(coll_hot, moon_pos + Vector((6.5, 0.0, -14.0)), track='-Z', up='Y')
    aim_obj_at(coll_spill, moon_pos + Vector((6.5, 0.0, -14.0)), track='-Z', up='Y')
    coll_hot.data.spot_size = math.radians(13.5)
    coll_hot.data.spot_blend = 0.72
    set_spot_falloff(coll_hot, 18000.0, 2.2)
    set_spot_falloff(coll_spill, 3200.0, 2.5)

    # S02b uses LUNAR_DISGUISE=0.88: pale sickly glow WITH unmistakable creeping dark-red veins & 3 eerie faint filaments!
    mat_eoc_boss.node_tree.nodes['LUNAR_DISGUISE'].outputs[0].default_value = 0.88
    eoc_peek.scale = (0.85, 0.85, 0.85)
    scene.render.filepath = os.path.join(S02_DIR, 's02b_moon_disguised_raw.png')
    bpy.ops.render.render(write_still=True)
    print(f"[S02b-BloodMoon] Done in {time.time() - t2:.1f}s")

    # ==========================================================================
    # LOOKDEV STILL B2: S04a / 16:9 Cover — Flashlight Wet Glint & Raw Crimson Flesh Reveal (ref_02 target!)
    # ==========================================================================
    t3 = time.time()
    print("[S04a] Rendering S04a Fake Moon & Wet Corneal Flashlight Glint Lookdev (ref_02 target)...")
    # Calibrated warm-neutral tactical beam hitting lower-left bruised belly so raw crimson flesh & branching arteries
    # stay deeply saturated through 44m of night mist while wet bumpy corneal specular hotspot pops brightly!
    aim_obj_at(coll_hot, moon_pos + Vector((-1.4, -1.5, -2.9)), track='-Z', up='Y')
    aim_obj_at(coll_spill, moon_pos + Vector((-1.4, -1.5, -2.9)), track='-Z', up='Y')
    coll_hot.data.color = hex_rgba('#fff3e8')[:3]
    for n in coll_hot.data.node_tree.nodes:
        if n.type == 'EMISSION':
            n.inputs['Color'].default_value = hex_rgba('#fff3e8')
    coll_hot.data.spot_size = math.radians(14.5)
    coll_hot.data.spot_blend = 0.88
    coll_hot.data.shadow_soft_size = 0.22
    set_spot_falloff(coll_hot, 52000.0, 4.6)
    set_spot_falloff(coll_spill, 5400.0, 3.2)
    # Slightly thin mist during high-altitude look-up so crimson capillaries punch crisply through 44m fog!
    for n in fog_obj.data.materials[0].node_tree.nodes:
        if n.type == 'VOLUME_SCATTER':
            n.inputs['Density'].default_value = 0.0140

    # Diffuse-only lunar edge rim + disable Sun glossy reflection on eyeball bottom grazing limb!
    rim_sky = add_light('MoonSoftSkyRim', 'POINT', energy=22000.0, color='#96bdd4',
                        loc=moon_pos + Vector((15.0, -5.0, 14.0)), size=8.0, col=col_lights)
    if hasattr(rim_sky.data, 'specular_factor'):
        rim_sky.data.specular_factor = 0.0
    rim_sky.visible_glossy = False
    if hasattr(moon_sun.data, 'specular_factor'):
        moon_sun.data.specular_factor = 0.0
    moon_sun.visible_glossy = False

    # Same 80° oblique pose, now fully exposed by direct tactical light (raw crimson vessels + glistening wet glare + twitching lower-left tendrils!)
    mat_eoc_boss.node_tree.nodes['LUNAR_DISGUISE'].outputs[0].default_value = 0.03
    eoc_peek.scale = (1.08, 1.08, 1.08)

    scene.render.filepath = os.path.join(S02_DIR, 's02b_moon_raw.png')
    bpy.ops.render.render(write_still=True)
    print(f"[S04a] Done in {time.time() - t3:.1f}s (total {time.time() - t0:.1f}s)")


if __name__ == '__main__':
    main()
