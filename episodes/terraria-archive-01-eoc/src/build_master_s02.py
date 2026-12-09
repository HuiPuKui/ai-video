"""
Terraria Analog Horror Archive #01 (V2.0) — Shared Master Pacific Northwest Forest + Shot S02 Lookdev
Blender 5.3.0 / Cycles Metal GPU

Strictly aligned to locked visual refs:
  - storyboard_refs/ref_01_s02_wooden_bridge_foreshadow.jpg
  - storyboard_refs/ref_02_s04a_fake_moon_flashlight_glint.jpg

Builds reusable master scene (`master_forest_v2.blend`) shared across S01–S08:
  1. High-res wet muddy gravel road + glistening rainwater puddles + CC0 2K PBR forest floor
  2. Real photogrammetry CC0 Douglas-fir forest (`fir_tree_01_b/c` hardware-instanced) + CC0 ferns, grass, mossy rocks, dry branches
  3. Hero 140-meter elevated wooden platform skybridge (5.4m high, individual weathered planks, X-braced timber trestles, knee braces, guardrails, unlit wooden torches every 2.25m)
  4. Weathered log Ranger Cabin (right midground, separate hinged door + warm interior window + porch bulb + rusted corrugated roof + chimney) & Watchtower security floodlight pole + cables
  5. Enlarged homogeneous volumetric mist domain (Z in [-12, +96]) + drifting semi-transparent night cloud layers
  6. Disguised giant "Full Moon" (`EoC_Phase1` V2 double-layer anatomical eyeball, tucked tendrils, pale matte lunar disguise state)
  7. S02 `BODYCAM-02` dual-color-temp off-camera flashlights (5000K lower-left + 6500K lower-right) with Cycles LightFalloff clamp.
"""

import glob
import math
import os
import random
import time
import bpy
import bmesh
from mathutils import Vector, Euler, Matrix

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
EP_DIR = os.path.dirname(SCRIPT_DIR)
ASSET_DIR = os.path.join(EP_DIR, "assets")
TEX_DIR = os.path.join(ASSET_DIR, "textures")
MOD_DIR = os.path.join(ASSET_DIR, "models")
S02_DIR = os.path.join(EP_DIR, "shots", "s02_lookdev")
MASTER_BLEND = os.path.join(EP_DIR, "master_forest_v2.blend")
os.makedirs(S02_DIR, exist_ok=True)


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


def configure_cycles_metal(scene, width=1920, height=1080, samples=64):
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
    if prefs is not None:
        cprefs = prefs.preferences
        try:
            cprefs.compute_device_type = 'METAL'
            cprefs.get_devices()
            for dev in cprefs.devices:
                if dev.type == 'METAL':
                    dev.use = True
                    use_gpu = True
                else:
                    dev.use = False
        except Exception as e:
            print(f"[WARN] Metal fallback: {e}")

    scene.cycles.device = 'GPU' if use_gpu else 'CPU'
    print(f"[RENDER] Cycles device={scene.cycles.device} (Metal={use_gpu}), samples={samples}")

    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.03
    scene.cycles.use_denoising = True
    try:
        scene.cycles.denoiser = 'OPENIMAGEDENOISE'
        scene.cycles.denoising_input_passes = 'RGB_ALBEDO_NORMAL'
    except Exception:
        pass

    scene.cycles.max_bounces = 6
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 3
    scene.cycles.transmission_bounces = 4
    scene.cycles.volume_bounces = 0
    scene.cycles.transparent_max_bounces = 10  # Higher for overlapping pine needle alpha cards!
    scene.cycles.sample_clamp_direct = 14.0
    scene.cycles.sample_clamp_indirect = 5.0
    scene.cycles.volume_step_rate = 3.5
    scene.cycles.volume_max_steps = 48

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
    scene.view_settings.exposure = 0.12

    # Subtle bloom glare
    ng = bpy.data.node_groups.new('PNWHorrorComp', 'CompositorNodeTree')
    ng.interface.new_socket(name='Image', in_out='OUTPUT', socket_type='NodeSocketColor')
    scene.compositing_node_group = ng
    rl = ng.nodes.new('CompositorNodeRLayers')
    gl = ng.nodes.new('CompositorNodeGlare')
    gl.inputs['Type'].default_value = 'Bloom'
    gl.inputs['Threshold'].default_value = 1.05
    gl.inputs['Strength'].default_value = 0.25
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
      - Vertex Color / Geometry road mask (`RoadMask` attribute):
        * Road (1.0): `brown_mud_rocks_01` (wet muddy gravel with low roughness & glossy rainwater puddles!)
        * Forest floor (0.0): `forest_ground_04` (dark wet pine needles, humus, moss)
    """
    mat = bpy.data.materials.new('PNW_ForestTerrain_Blended')
    nt = mat.node_tree
    bsdf = nt.nodes.get('Principled BSDF')

    tc = nt.nodes.new('ShaderNodeTexCoord')
    mp_road = nt.nodes.new('ShaderNodeMapping')
    mp_road.inputs['Scale'].default_value = (0.36, 0.36, 0.36)
    nt.links.new(tc.outputs['Object'], mp_road.inputs['Vector'])

    mp_floor = nt.nodes.new('ShaderNodeMapping')
    mp_floor.inputs['Scale'].default_value = (0.28, 0.28, 0.28)
    nt.links.new(tc.outputs['Object'], mp_floor.inputs['Vector'])

    # Attribute RoadMask (0=forest, 1=gravel road) and PuddleMask (0=dry/damp, 1=standing puddle)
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

    # Road maps (`brown_mud_rocks_01`)
    r_diff = tex_node('brown_mud_rocks_01', 'Diffuse', 'sRGB', mp_road)
    r_rough = tex_node('brown_mud_rocks_01', 'Rough', 'Non-Color', mp_road)
    r_nor = tex_node('brown_mud_rocks_01', 'nor_gl', 'Non-Color', mp_road)

    # Forest floor maps (`forest_ground_04`)
    f_diff = tex_node('forest_ground_04', 'Diffuse', 'sRGB', mp_floor)
    f_rough = tex_node('forest_ground_04', 'Rough', 'Non-Color', mp_floor)
    f_nor = tex_node('forest_ground_04', 'nor_gl', 'Non-Color', mp_floor)

    # Blend Base Color
    mix_col = nt.nodes.new('ShaderNodeMix')
    mix_col.data_type = 'RGBA'
    nt.links.new(attr_road.outputs['Fac'], mix_col.inputs['Factor'])
    nt.links.new(f_diff.outputs['Color'], mix_col.inputs[6])
    nt.links.new(r_diff.outputs['Color'], mix_col.inputs[7])

    # Darken slightly for wet Pacific Northwest rain-soaked mud (and darken puddles further!)
    dark_wet = nt.nodes.new('ShaderNodeMix')
    dark_wet.data_type = 'RGBA'
    dark_wet.blend_type = 'MULTIPLY'
    dark_wet.inputs['Factor'].default_value = 1.0
    nt.links.new(mix_col.outputs[2], dark_wet.inputs[6])
    dark_wet.inputs[7].default_value = (0.18, 0.20, 0.19, 1.0)

    puddle_dark = nt.nodes.new('ShaderNodeMix')
    puddle_dark.data_type = 'RGBA'
    nt.links.new(attr_puddle.outputs['Fac'], puddle_dark.inputs['Factor'])
    nt.links.new(dark_wet.outputs[2], puddle_dark.inputs[6])
    puddle_dark.inputs[7].default_value = (0.025, 0.032, 0.036, 1.0)
    nt.links.new(puddle_dark.outputs[2], bsdf.inputs['Base Color'])

    # Blend Roughness: wet mud (~0.42x) -> mirror-like puddles (0.015)!
    mix_r = nt.nodes.new('ShaderNodeMix')
    mix_r.data_type = 'FLOAT'
    nt.links.new(attr_road.outputs['Fac'], mix_r.inputs['Factor'])
    nt.links.new(f_rough.outputs['Color'], mix_r.inputs[2])
    nt.links.new(r_rough.outputs['Color'], mix_r.inputs[3])

    wet_r = nt.nodes.new('ShaderNodeMath')
    wet_r.operation = 'MULTIPLY'
    wet_r.inputs[1].default_value = 0.48
    nt.links.new(mix_r.outputs[0], wet_r.inputs[0])

    puddle_r = nt.nodes.new('ShaderNodeMix')
    puddle_r.data_type = 'FLOAT'
    nt.links.new(attr_puddle.outputs['Fac'], puddle_r.inputs['Factor'])
    nt.links.new(wet_r.outputs['Value'], puddle_r.inputs[2])
    puddle_r.inputs[3].default_value = 0.015
    nt.links.new(puddle_r.outputs[0], bsdf.inputs['Roughness'])

    if 'Coat Weight' in bsdf.inputs:
        nt.links.new(attr_puddle.outputs['Fac'], bsdf.inputs['Coat Weight'])
        bsdf.inputs['Coat Roughness'].default_value = 0.012

    # Blend Normals & flatten normals inside standing water puddles!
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
    noise.inputs['Scale'].default_value = 4.5
    noise.inputs['Detail'].default_value = 9.0
    noise.inputs['Roughness'].default_value = 0.65

    ramp_sky = nt.nodes.new('ShaderNodeValToRGB')
    ramp_sky.color_ramp.elements[0].position = 0.0
    ramp_sky.color_ramp.elements[0].color = hex_rgba('#13222b')
    ramp_sky.color_ramp.elements[1].position = 0.45
    ramp_sky.color_ramp.elements[1].color = hex_rgba('#040a0f')

    ramp_cloud = nt.nodes.new('ShaderNodeValToRGB')
    ramp_cloud.color_ramp.elements[0].position = 0.42
    ramp_cloud.color_ramp.elements[0].color = hex_rgba('#000000')
    ramp_cloud.color_ramp.elements[1].position = 0.78
    ramp_cloud.color_ramp.elements[1].color = hex_rgba('#1d3340')

    mix = nt.nodes.new('ShaderNodeMix')
    mix.data_type = 'RGBA'
    mix.blend_type = 'ADD'
    mix.inputs['Factor'].default_value = 0.72

    nt.links.new(tc.outputs['Generated'], sep.inputs['Vector'])
    nt.links.new(sep.outputs['Z'], ramp_sky.inputs['Fac'])
    nt.links.new(tc.outputs['Generated'], noise.inputs['Vector'])
    nt.links.new(noise.outputs['Fac'], ramp_cloud.inputs['Fac'])
    nt.links.new(ramp_sky.outputs['Color'], mix.inputs[6])
    nt.links.new(ramp_cloud.outputs['Color'], mix.inputs[7])
    nt.links.new(mix.outputs[2], bg.inputs['Color'])
    bg.inputs['Strength'].default_value = 0.30
    nt.links.new(bg.outputs['Background'], out.inputs['Surface'])


def make_fog_material(density=0.0150):
    mat = bpy.data.materials.new('PNW_ValleyMist')
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    vol = nt.nodes.new('ShaderNodeVolumeScatter')
    vol.inputs['Color'].default_value = hex_rgba('#7999ab')
    vol.inputs['Density'].default_value = density
    vol.inputs['Anisotropy'].default_value = 0.66
    nt.links.new(vol.outputs['Volume'], out.inputs['Volume'])
    return mat


def make_cloud_wisp_mat(name='NightCloudWisp'):
    """Soft semi-transparent drifting cloud veil in front of the fake full moon (ref_02/ref_03)."""
    mat = bpy.data.materials.new(name)
    nt = mat.node_tree
    bsdf = nt.nodes.get('Principled BSDF')
    bsdf.inputs['Base Color'].default_value = hex_rgba('#7592a3')
    bsdf.inputs['Emission Color'].default_value = hex_rgba('#364d5c')
    bsdf.inputs['Emission Strength'].default_value = 0.28
    bsdf.inputs['Roughness'].default_value = 1.0
    if 'Specular IOR Level' in bsdf.inputs:
        bsdf.inputs['Specular IOR Level'].default_value = 0.0

    tc = nt.nodes.new('ShaderNodeTexCoord')
    sub = nt.nodes.new('ShaderNodeVectorMath')
    sub.operation = 'SUBTRACT'
    sub.inputs[1].default_value = (0.5, 0.5, 0.0)
    nt.links.new(tc.outputs['UV'], sub.inputs[0])

    vlen = nt.nodes.new('ShaderNodeVectorMath')
    vlen.operation = 'LENGTH'
    nt.links.new(sub.outputs['Vector'], vlen.inputs[0])

    edge_fade = nt.nodes.new('ShaderNodeMapRange')
    edge_fade.clamp = True
    edge_fade.inputs['From Min'].default_value = 0.14
    edge_fade.inputs['From Max'].default_value = 0.48
    edge_fade.inputs['To Min'].default_value = 1.0
    edge_fade.inputs['To Max'].default_value = 0.0
    nt.links.new(vlen.outputs['Value'], edge_fade.inputs['Value'])

    n = nt.nodes.new('ShaderNodeTexNoise')
    n.inputs['Scale'].default_value = 3.8
    n.inputs['Detail'].default_value = 9.0
    n.inputs['Roughness'].default_value = 0.65
    nt.links.new(tc.outputs['UV'], n.inputs['Vector'])

    nramp = nt.nodes.new('ShaderNodeMapRange')
    nramp.clamp = True
    nramp.inputs['From Min'].default_value = 0.38
    nramp.inputs['From Max'].default_value = 0.74
    nramp.inputs['To Min'].default_value = 0.0
    nramp.inputs['To Max'].default_value = 0.58
    nt.links.new(n.outputs['Fac'], nramp.inputs['Value'])

    mul = nt.nodes.new('ShaderNodeMath')
    mul.operation = 'MULTIPLY'
    nt.links.new(edge_fade.outputs['Result'], mul.inputs[0])
    nt.links.new(nramp.outputs['Result'], mul.inputs[1])
    nt.links.new(mul.outputs['Value'], bsdf.inputs['Alpha'])
    return mat


# ==============================================================================
# TERRAIN + WET GRAVEL ROAD + PUDDLES
# ==============================================================================

def road_center_x(y):
    """Gently winding muddy forest track matching ref_01 perspective."""
    return 0.55 * math.sin((y - 6.0) * 0.11) - 0.12 * max(0.0, y - 16.0) * 0.25


def terrain_height(x, y):
    rc = road_center_x(y)
    dist_road = abs(x - rc)
    # Gentle natural forest valley floor (NO steep grey ski-ramp behind bridge!)
    bank = 0.42 * (1.0 - math.exp(-((max(0.0, dist_road - 1.85)) ** 2) / 14.0))
    valley_sides = 0.0032 * (x * x)
    far_ridge = max(0.0, (y - 54.0) * 0.038)
    undul = (
        0.22 * math.sin(x * 0.16 + y * 0.11)
        + 0.12 * math.cos(x * 0.32 - y * 0.20)
    )
    rut = 0.0
    if dist_road < 2.2:
        w = math.exp(-((dist_road - 0.78) ** 2) / 0.12)
        rut = -0.075 * w
        p1 = math.exp(-((x - (road_center_x(7.6) - 0.55)) ** 2 / 0.55 + (y - 7.6) ** 2 / 1.4))
        p2 = math.exp(-((x - (road_center_x(9.2) + 0.58)) ** 2 / 0.48 + (y - 9.2) ** 2 / 1.2))
        rut -= 0.055 * (p1 + p2)
    return valley_sides * 0.32 + bank + far_ridge + undul * (0.22 if dist_road < 2.0 else 1.0) + rut


def build_terrain(col, mat_terrain):
    """High-resolution terrain around the trail (0.28m verts near road!) + vertex masks for Road & Puddles."""
    bm = bmesh.new()
    # Non-uniform X and Y grids: ultra-dense along foreground trail, wider at valley edges!
    xs = []
    for i in range(18):
        t = i / 18.0
        xs.append(-75.0 + (75.0 - 9.0) * (t ** 0.72))
    for i in range(72):
        xs.append(-9.0 + 18.0 * (i / 72.0))
    for i in range(1, 19):
        t = i / 18.0
        xs.append(9.0 + (75.0 - 9.0) * (t ** 1.38))

    ys = []
    for i in range(8):
        ys.append(-10.0 + 12.0 * (i / 8.0))
    for i in range(96):
        ys.append(2.0 + 34.0 * (i / 96.0))
    for i in range(1, 36):
        t = i / 35.0
        ys.append(36.0 + 84.0 * (t ** 1.25))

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

    # Add float attributes RoadMask and PuddleMask per vertex
    road_attr = mesh.attributes.new(name='RoadMask', type='FLOAT', domain='POINT')
    puddle_attr = mesh.attributes.new(name='PuddleMask', type='FLOAT', domain='POINT')

    road_vals = []
    puddle_vals = []
    for v in mesh.vertices:
        x, y = v.co.x, v.co.y
        rc = road_center_x(y)
        d = abs(x - rc)
        # Organic wavy road edge
        wiggle = 0.28 * math.sin(y * 0.75) + 0.16 * math.cos(y * 1.9 + x)
        rm = max(0.0, min(1.0, 1.0 - (d - (1.45 + wiggle)) / 0.85))
        if y > 55.0:
            rm *= max(0.0, 1.0 - (y - 55.0) / 15.0)
        road_vals.append(rm)

        # Two crisp rain puddles in the foreground tire ruts matching ref_01!
        p1 = math.exp(-((x - (road_center_x(7.8) - 0.55)) ** 2 / 0.36 + (y - 7.8) ** 2 / 0.95))
        p2 = math.exp(-((x - (road_center_x(9.4) + 0.62)) ** 2 / 0.30 + (y - 9.4) ** 2 / 0.80))
        p3 = math.exp(-((x - (road_center_x(13.8) - 0.25)) ** 2 / 0.45 + (y - 13.8) ** 2 / 1.35))
        pm = max(0.0, min(1.0, (max(p1, p2, p3 * 0.78) - 0.28) / 0.32))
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
    """Import a CC0 glTF once and recenter each mesh's bottom-base pivot cleanly to (0, 0, 0)!"""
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
                # Sample up to ~20k verts for instant speed even on 2.3M poly fir trees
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
                print(f"  [PIVOT] {o.name}: recentered ({cx:+.2f}, {cy:+.2f}, {z_min:+.2f}) -> (0,0,0)")
            meshes.append((o.name, m))
        bpy.data.objects.remove(o, do_unlink=True)
    return meshes


def enhance_tree_bark_and_foliage(firs, mat_pine_bark):
    """Replace smooth low-contrast bark slots on fir_tree_01 with our sharp 2K CC0 furrowed pine_bark PBR!"""
    for _, m in firs:
        for i, mat in enumerate(m.materials):
            if mat and ('bark' in mat.name.lower() or 'trunk' in mat.name.lower() or i == 0):
                m.materials[i] = mat_pine_bark


def darken_foliage_materials(meshes, tint=(0.55, 0.62, 0.56)):
    """Give downloaded CC0 greenery a cohesive damp Pacific Northwest night color harmony."""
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
            # Slightly damp sheen on foliage
            if 'Coat Weight' in bsdf.inputs:
                bsdf.inputs['Coat Weight'].default_value = 0.22
                bsdf.inputs['Coat Roughness'].default_value = 0.35


def populate_photoreal_forest_and_undergrowth(col_trees, col_foliage, mat_pine_bark):
    """Scatter hardware-instanced real photogrammetry Douglas-fir trees + ferns + grass + mossy rocks + branches."""
    print("[ASSETS] Importing CC0 photogrammetry fir trees & forest undergrowth...")
    firs = import_gltf_meshes('fir_tree_01', keep_names=['fir_tree_01_b_LOD0', 'fir_tree_01_c_LOD0'], center_base=True)
    ferns = import_gltf_meshes('fern_02', center_base=True)
    grasses = import_gltf_meshes('grass_medium_01', keep_names=['large', 'mid', 'tall'], center_base=True)
    rocks = import_gltf_meshes('rock_moss_set_01', center_base=True)
    branches = import_gltf_meshes('dry_branches_medium_01', center_base=True)

    darken_foliage_materials(firs, tint=(0.34, 0.39, 0.34))
    enhance_tree_bark_and_foliage(firs, mat_pine_bark)
    darken_foliage_materials(ferns, tint=(0.38, 0.44, 0.34))
    darken_foliage_materials(grasses, tint=(0.36, 0.42, 0.32))
    darken_foliage_materials(rocks, tint=(0.40, 0.44, 0.40))

    rng = random.Random(20261209)

    def place_inst(name, mesh, loc, rot_z=0.0, scale=1.0, tilt=(0.0, 0.0), col=col_trees):
        o = bpy.data.objects.new(name, mesh)
        o.location = loc
        o.rotation_euler = (tilt[0], tilt[1], rot_z)
        o.scale = (scale, scale, scale) if isinstance(scale, (int, float)) else scale
        link_obj(o, col)
        return o

    # --- 1. HERO FRAMING DOUGLAS-FIR TRUNKS (EXACT ref_01 composition, roots firmly sunk!) ---
    fir_hero = firs[0][1] if len(firs) > 0 else None
    fir_fast = firs[-1][1] if len(firs) > 0 else None

    hero_tree_specs = [
        # (x, y, scale, rot_z, use_hero)
        # Left foreground massive framing trunk (left of gravel trail, cleanly outside bridge brace!)
        (-3.4, 10.2, 1.46, 0.6, True),
        # Left outer trunk
        (-6.2, 14.2, 1.52, 2.1, True),
        # Right foreground massive framing trunk (right of trail, framing bridge right trestle!)
        (4.1, 10.6, 1.46, 4.0, True),
        # Right trunk framing bridge right & partially screening cabin!
        (5.6, 15.8, 1.42, 1.2, True),
        # Outer left & right dense framing canopy walls
        (-7.4, 9.5, 1.35, 3.3, False),
        (7.8, 10.2, 1.35, 5.1, False),
        (-5.6, 22.5, 1.32, 1.9, False),
        (6.4, 22.2, 1.32, 0.4, False),
        # Close overhang branch framers at extreme top-left / top-right corners (ref_01 & ref_02!)
        (-4.9, 6.0, 1.25, 2.8, True),
        (5.2, 6.2, 1.25, 5.5, True),
        # Iconic ref_02 moon-framing Douglas-firs (cleanly left & right of x=-1.2!)
        (-7.8, 30.5, 1.55, 1.4, True),
        (6.2, 31.2, 1.58, 4.7, True),
        # One subtle misty fir crown peeking across the bottom-right rim of the moon (EXACT ref_02 silhouette!)
        (1.6, 44.5, 1.05, 2.5, False),
    ]
    for i, (tx, ty, sc, rz, is_hero) in enumerate(hero_tree_specs):
        tz = terrain_height(tx, ty) - 0.28  # Now that pivot z_min=0, plant root collar cleanly in soil!
        m = fir_hero if (is_hero and fir_hero) else fir_fast
        if m:
            place_inst(f'HeroFir_{i:02d}', m, (tx, ty, tz), rot_z=rz,
                       scale=(sc * 1.08, sc * 1.08, sc * 1.25),
                       tilt=(rng.uniform(-0.02, 0.02), rng.uniform(-0.02, 0.02)), col=col_trees)

    # --- 2. DENSE PACIFIC NORTHWEST FOREST WALLS & MISTY VALLEY SILHOUETTES (~115 trees) ---
    if fir_fast:
        idx = 0
        for _ in range(95):
            ty = rng.uniform(10.0, 62.0)
            rc = road_center_x(ty)
            min_clear = 4.5 + (0.10 * max(0.0, ty - 14.0))
            side = -1 if rng.random() < 0.5 else 1
            tx = rc + side * rng.uniform(min_clear, min_clear + 28.0)
            # Protect moon upward sightline cone from (0, 21.8) -> (-1.2, 68.0) — ZERO center poles!
            if ty > 18.0 and abs(tx - (-1.2)) < 7.2:
                continue
            if math.hypot(tx - 10.5, ty - 26.8) < 5.8:
                continue
            if abs(ty - 16.5) < 2.2 and abs(tx) < 12.0:
                continue
            tz = terrain_height(tx, ty) - 1.15
            sc = rng.uniform(1.0, 1.65)
            place_inst(f'ForestFir_{idx:03d}', fir_fast, (tx, ty, tz),
                       rot_z=rng.uniform(0, 2 * math.pi),
                       scale=(sc, sc, sc * rng.uniform(1.08, 1.32)),
                       tilt=(rng.uniform(-0.03, 0.03), rng.uniform(-0.03, 0.03)), col=col_trees)
            idx += 1

        # Far misty valley conifer treeline across y=48..92 (serrated PNW silhouette BELOW the moon!)
        for ix in range(-22, 23, 2):
            tx = ix * 1.95 + rng.uniform(-1.1, 1.1)
            ty = rng.uniform(48.0, 88.0)
            # Keep center-sky conifers well below the moon disc so NO trunk slices through the moon!
            if abs(tx - (-1.2)) < 7.5 and ty < 68.0:
                ty += 16.0
            tz = terrain_height(tx, ty) - 1.25
            sc = rng.uniform(0.90, 1.25) if abs(tx - (-1.2)) < 8.0 else rng.uniform(1.15, 1.68)
            place_inst(f'RidgeFir_{idx:03d}', fir_fast, (tx, ty, tz),
                       rot_z=rng.uniform(0, 2 * math.pi),
                       scale=(sc, sc, sc * rng.uniform(1.05, 1.25)), col=col_trees)
            idx += 1

    # --- 3. LUSH FOREGROUND & ROADSIDE FERNS, GRASS, MOSSY ROCKS & TWIGS (ref_01!) ---
    if ferns:
        for i in range(150):
            fy = rng.uniform(3.0, 26.0)
            rc = road_center_x(fy)
            side = -1 if (i % 2 == 0) else 1
            fx = rc + side * rng.uniform(1.30, 5.6)
            fz = terrain_height(fx, fy) - 0.04
            _, fm = ferns[i % len(ferns)]
            sc = rng.uniform(1.25, 2.25)
            place_inst(f'Fern_{i:03d}', fm, (fx, fy, fz),
                       rot_z=rng.uniform(0, 2 * math.pi), scale=sc,
                       tilt=(rng.uniform(-0.14, 0.14), rng.uniform(-0.14, 0.14)), col=col_foliage)

    if grasses:
        for i in range(160):
            gy = rng.uniform(3.2, 24.0)
            rc = road_center_x(gy)
            side = -1 if rng.random() < 0.5 else 1
            gx = rc + side * rng.uniform(1.20, 4.6)
            gz = terrain_height(gx, gy) - 0.03
            _, gm = grasses[i % len(grasses)]
            sc = rng.uniform(1.6, 3.0)
            place_inst(f'Grass_{i:03d}', gm, (gx, gy, gz),
                       rot_z=rng.uniform(0, 2 * math.pi), scale=sc, col=col_foliage)

    if rocks:
        for i in range(22):
            ry = rng.uniform(4.5, 26.0)
            rc = road_center_x(ry)
            side = -1 if (i % 2 == 0) else 1
            rx = rc + side * rng.uniform(1.75, 5.5)
            rz = terrain_height(rx, ry) - 0.08
            _, rm = rocks[i % len(rocks)]
            sc = rng.uniform(0.18, 0.52)
            place_inst(f'MossRock_{i:02d}', rm, (rx, ry, rz),
                       rot_z=rng.uniform(0, 2 * math.pi), scale=sc, col=col_foliage)

    if branches:
        for i in range(26):
            by = rng.uniform(4.5, 20.0)
            rc = road_center_x(by)
            bx = rc + rng.uniform(-2.6, 2.6)
            bz = terrain_height(bx, by) + 0.01
            _, bm_mesh = branches[i % len(branches)]
            sc = rng.uniform(0.45, 1.05)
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
    """Unlit Terraria survival wooden torch (tapered wooden handle + wrapped tar/cloth head)."""
    bm = bmesh.new()
    # Wooden stick (height 0.62m)
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=8, radius1=0.022, radius2=0.032, depth=0.58)
    for v in bm.verts:
        v.co.z += 0.29
    # Wrapped dark cloth/char head at top (z = 0.56..0.72)
    ret = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=10, radius1=0.044, radius2=0.036, depth=0.16)
    head_verts = ret['verts']
    for v in head_verts:
        v.co.z += 0.64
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
    Build the iconic 140m elevated Terraria Wooden Platform Skybridge (ref_01, ref_04, ref_06!):
      - Crosses the forest road at y = 16.5m, elevation z_deck = 5.15m (angled -8 deg for cinematic perspective!)
      - Heavy X-braced timber trestle bents flanking road cleanly at x = -4.2m and +3.9m, then every 8m out to +-68m
      - Individual weathered deck planks (with authentic 2.5cm light-slit gaps + subtle random jitter!)
      - Double horizontal timber guardrails + vertical posts + diagonal knee braces
      - Row of UNLIT wooden torches mounted along the railing posts (ready to ignite 1 hero torch in S06!)
    """
    root = bpy.data.objects.new('WoodenSkybridge_140m', None)
    # Place bridge crossing cleanly in front of S02 camera (y=16.2m, z=5.05m above road center!)
    road_z = terrain_height(road_center_x(16.2), 16.2)
    deck_z = road_z + 4.95
    root.location = (0.0, 16.2, deck_z)
    root.rotation_euler = (0.0, 0.0, math.radians(-8.5))
    link_obj(root, col)

    bridge_len = 136.0
    deck_w = 1.95

    # 1. Twin heavy longitudinal stringer beams running full length
    for sy in (-0.72, 0.72):
        add_box_uv(f'BridgeStringer_{sy:+.2f}', (bridge_len, 0.18, 0.28), (0.0, sy, -0.17),
                   mat=mat_timber_dark, col=col, parent=root, bevel=0.015)

    # 2. Individual rough-hewn deck planks (merged into ONE super-fast mesh with subtle organic plank gaps!)
    rng = random.Random(140)
    bm_planks = bmesh.new()
    plank_pitch = 0.24
    n_planks = int(bridge_len / plank_pitch)
    for i in range(n_planks):
        px = -bridge_len * 0.5 + (i + 0.5) * plank_pitch
        pw = plank_pitch - rng.uniform(0.022, 0.036)
        pl = deck_w + rng.uniform(-0.08, 0.08)
        pt = 0.055 + rng.uniform(-0.005, 0.006)
        dz = rng.uniform(-0.006, 0.006)
        rx = rng.uniform(-0.008, 0.008)
        ry = rng.uniform(-0.006, 0.006)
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

    # 3. Double horizontal timber guardrails (both front & back sides)
    for sy in (-0.94, 0.94):
        add_box_uv(f'BridgeRailTop_{sy:+.2f}', (bridge_len, 0.08, 0.10), (0.0, sy, 1.02),
                   mat=mat_plank_light, col=col, parent=root, bevel=0.008)
        add_box_uv(f'BridgeRailMid_{sy:+.2f}', (bridge_len, 0.07, 0.09), (0.0, sy, 0.54),
                   mat=mat_plank_light, col=col, parent=root, bevel=0.008)
        # Toe curb board along deck edge
        add_box_uv(f'BridgeCurb_{sy:+.2f}', (bridge_len, 0.09, 0.11), (0.0, sy * 0.96, 0.08),
                   mat=mat_timber_dark, col=col, parent=root, bevel=0.008)

    # 4. Vertical railing posts + UNLIT Terraria torches every 2.25m (merged posts + instanced torches!)
    bm_posts = bmesh.new()
    torch_mesh = build_torch_mesh('UnlitWoodenTorchMesh', mat_timber_dark, mat_char)
    post_xs = [x for x in range(-66, 67, 2)]  # every 2.0m!
    for idx, px in enumerate(post_xs):
        for sy in (-0.94, 0.94):
            m_post = Matrix.Translation((px, sy, 0.52)) @ Matrix.Diagonal((0.11, 0.11, 1.24, 1.0))
            bmesh.ops.create_cube(bm_posts, size=1.0, matrix=m_post)
        # Mount unlit wooden torches every 2.0m on front railing (and alternating back) — iconic ref_01 detail!
        if abs(px) <= 32 and (idx % 1 == 0):
            t_obj = bpy.data.objects.new(f'BridgeTorch_{px:+03d}', torch_mesh)
            t_obj.location = (px, -0.94, 1.06)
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

    # 5. Heavy Timber Trestle Support Bents (X-bracing + diagonal knee braces, flanking road cleanly!)
    # Road sits around x ~ 0, so place hero framing bents at x = -4.0 and x = +4.1 (like ref_01!), then every 8m
    bent_xs = [-4.0, 4.1] + [x for x in range(-60, -10, 8)] + [x for x in range(12, 62, 8)]
    bm_trestle = bmesh.new()

    def add_beam_bm(p0, p1, thick=0.18):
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
        h_leg = 6.6  # deep enough to plant firmly into sloping valley floor!
        # Twin vertical support legs
        for sy in (-0.82, 0.82):
            add_beam_bm((bx, sy, -h_leg), (bx, sy, -0.15), thick=0.22)
        # Cross cap beam right under stringers
        add_beam_bm((bx, -1.05, -0.34), (bx, 1.05, -0.34), thick=0.20)
        # Mid horizontal tie beam
        add_beam_bm((bx, -0.88, -2.85), (bx, 0.88, -2.85), thick=0.15)
        # X-cross diagonal braces between legs (ref_01 right pillar & ref_06!)
        add_beam_bm((bx, -0.80, -0.55), (bx, 0.80, -2.75), thick=0.12)
        add_beam_bm((bx, 0.80, -0.55), (bx, -0.80, -2.75), thick=0.12)
        add_beam_bm((bx, -0.80, -2.95), (bx, 0.80, -5.20), thick=0.12)
        add_beam_bm((bx, 0.80, -2.95), (bx, -0.80, -5.20), thick=0.12)
        # Longitudinal diagonal knee braces supporting the deck span (iconic ref_01 silhouette!)
        for sy in (-0.72, 0.72):
            add_beam_bm((bx, sy, -1.75), (bx - 1.55, sy, -0.22), thick=0.14)
            add_beam_bm((bx, sy, -1.75), (bx + 1.55, sy, -0.22), thick=0.14)

    mesh_trestle = bpy.data.meshes.new('BridgeTrestleBentsMesh')
    bm_trestle.to_mesh(mesh_trestle)
    bm_trestle.free()
    obj_trestle = bpy.data.objects.new('BridgeTrestleBents', mesh_trestle)
    obj_trestle.data.materials.append(mat_timber_dark)
    obj_trestle.parent = root
    link_obj(obj_trestle, col)

    return root


# ==============================================================================
# RANGER CABIN (WITH HINGED DOOR + SPLIT LIGHTS) & FLOODLIGHT POLE
# ==============================================================================

def build_sagging_cable(name, p0, p1, sag=0.9, radius=0.016, mat=None, col=None, segs=22):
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
    Weathered log Ranger Cabin tucked at right-midground (9.4, 24.5) — visible through spruce trunks in S02 (ref_01)
    AND clear hero anchor in S06/S07 CAM-04 watchtower & S08 dawn shot!
    """
    cx, cy = 9.4, 24.5
    cz = terrain_height(cx, cy) - 0.25
    root = bpy.data.objects.new('RangerCabinRoot', None)
    root.location = (cx, cy, cz)
    root.rotation_euler = (0.0, 0.0, math.radians(-28.0))
    link_obj(root, col)

    cw, cd, ch = 5.4, 4.6, 2.95
    ridge_h = 1.55
    hw, hd = cw * 0.5, cd * 0.5

    add_box_uv('CabinBody', (cw, cd, ch), (0, 0, ch * 0.5), mat=mat_cabin_wood, col=col, parent=root)
    # Horizontal timber log accent relief
    for iz in range(7):
        add_box_uv(f'CabinLog_{iz}', (cw + 0.09, cd + 0.09, 0.11), (0, 0, 0.22 + iz * 0.44),
                   mat=mat_trim, col=col, parent=root, bevel=0.015)

    # Solid gable triangles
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

    # Porch & hinged door (with glowing interior backing for S05/S06!)
    add_box_uv('PorchDeck', (cw + 0.25, 1.20, 0.22), (0, -hd - 0.58, 0.12), mat=mat_trim, col=col, parent=root)
    for px in (-hw + 0.15, -0.60, hw - 0.15):
        add_box_uv(f'PorchPost_{px:+.1f}', (0.12, 0.12, ch), (px, -hd - 0.90, ch * 0.5), mat=mat_trim, col=col, parent=root)

    # Interior warm doorway plane (revealed when hinged door opens!)
    add_box_uv('CabinDoorInteriorGlow', (0.90, 0.02, 2.02), (-1.45, -hd - 0.01, 1.12),
               mat=mat_warm_interior, col=col, parent=root, bevel=0.0)
    door_hinge = bpy.data.objects.new('CabinDoorHinge', None)
    door_hinge.location = (-1.925, -hd - 0.04, 1.12)
    door_hinge.rotation_euler = (0.0, 0.0, 0.0)  # Closed in S02; opens +78 deg in S05/S08!
    door_hinge.parent = root
    link_obj(door_hinge, col)
    add_box_uv('CabinDoor', (0.95, 0.08, 2.04), (0.475, 0.0, 0.0), mat=mat_trim, col=col, parent=door_hinge)

    # Mullioned glowing warm window on front-right (visible dimly through pines in S02 ref_01!)
    add_box_uv('CabinWindowGlow', (1.18, 0.08, 0.96), (0.85, -hd - 0.02, 1.62),
               mat=mat_warm_interior, col=col, parent=root, bevel=0.0)
    add_box_uv('CabinWinMullV', (0.07, 0.13, 1.02), (0.85, -hd - 0.03, 1.62), mat=mat_trim, col=col, parent=root, bevel=0.0)
    add_box_uv('CabinWinMullH', (1.24, 0.13, 0.07), (0.85, -hd - 0.03, 1.62), mat=mat_trim, col=col, parent=root, bevel=0.0)
    # Also add a tiny side window facing left toward the road (-X face) so ref_01 right-side glow reads clearly!
    add_box_uv('CabinSideWinGlow', (0.08, 0.92, 0.88), (-hw - 0.02, -0.4, 1.62),
               mat=mat_warm_interior, col=col, parent=root, bevel=0.0)
    add_box_uv('CabinSideMullV', (0.12, 0.06, 0.94), (-hw - 0.03, -0.4, 1.62), mat=mat_trim, col=col, parent=root, bevel=0.0)
    add_box_uv('CabinSideMullH', (0.12, 0.96, 0.06), (-hw - 0.03, -0.4, 1.62), mat=mat_trim, col=col, parent=root, bevel=0.0)

    add_cyl('CabinPorchBulb', 0.075, 0.075, 0.12, (-1.45, -hd - 0.18, 2.38), mat=mat_warm_porch, col=col, parent=root)

    # Watchtower security floodlight pole (far left-rear of S02 road, hero foreground in S06/S07 CAM-04!)
    px, py = -6.8, 12.2
    pz = terrain_height(px, py)
    pole_h = 9.6
    add_cyl('FloodPole', 0.13, 0.09, pole_h, (px, py, pz + pole_h * 0.5), mat=mat_rust, col=col)
    add_box_uv('FloodArm', (1.25, 0.10, 0.10), (px + 0.45, py, pz + pole_h - 0.35), mat=mat_rust, col=col)
    add_box_uv('FloodHousing', (0.48, 0.32, 0.22), (px + 0.95, py + 0.15, pz + pole_h - 0.50),
               rot=(-0.45, 0.0, -0.35), mat=mat_rust, col=col)
    add_box_uv('FloodLens', (0.40, 0.24, 0.04), (px + 0.98, py + 0.20, pz + pole_h - 0.60),
               rot=(-0.45, 0.0, -0.35), mat=mat_lamp_cold, col=col, bevel=0.0)

    bpy.context.view_layer.update()
    porch_world = root.matrix_world @ Vector((-1.45, -hd - 0.35, 2.28))
    side_win_world = root.matrix_world @ Vector((-hw - 0.45, -0.4, 1.62))
    wire_hook = root.matrix_world @ Vector((-hw, -hd * 0.3, ch + 0.45))
    build_sagging_cable('PowerWire_Cabin', Vector((px, py, pz + pole_h - 0.45)), wire_hook,
                        sag=1.35, radius=0.015, mat=mat_rust, col=col)
    return porch_world, side_win_world, Vector((px + 0.98, py + 0.25, pz + pole_h - 0.65))


# ==============================================================================
# V2 EYE OF CTHULHU PHASE 1 (DISGUISED "FULL MOON" + LUNAR_DISGUISE DRIVER)
# ==============================================================================

def make_eoc_v2_disguisable_mat(name='EoC_V2_Boss_Mat', lunar_disguise=1.0):
    """
    V2 Upgraded Anatomical Eyeball Shader (aligned to ref_02 & ref_03 + official eoc_p1.png!):
      - `lunar_disguise` Value node (1.0 = matte hazy pale full moon in S02/S04a; 0.0 = wet bloodshot staring Eye in S04b/S06!)
      - Includes subtle outer glacial-blue + inner dark-olive-green iris detail from official `eoc_p1.png` & `ref_03`!
      - Pushes dark crimson rear flesh back to Y in [+0.55, +0.92] so the 118° side flank reads cleanly as a pale misty full moon!
    """
    mat = bpy.data.materials.new(name)
    nt = mat.node_tree
    bsdf = nt.nodes.get('Principled BSDF')

    # Master animation control node: lunar_disguise (0.0=Monster, 1.0=Full Moon Disguise)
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
    iris_rad_mask.inputs['From Min'].default_value = 0.44
    iris_rad_mask.inputs['From Max'].default_value = 0.475
    iris_rad_mask.inputs['To Min'].default_value = 1.0
    iris_rad_mask.inputs['To Max'].default_value = 0.0
    nt.links.new(r_xz.outputs['Value'], iris_rad_mask.inputs['Value'])

    is_iris = nt.nodes.new('ShaderNodeMath'); is_iris.operation = 'MULTIPLY'
    nt.links.new(iris_rad_mask.outputs['Result'], is_iris.inputs[0])
    nt.links.new(front_mask.outputs['Result'], is_iris.inputs[1])

    # --- A. IRIS (glacial blue outer + subtle dark olive-teal inner ring matching ref_03 & eoc_p1.png!) ---
    ang = nt.nodes.new('ShaderNodeMath'); ang.operation = 'ARCTAN2'
    nt.links.new(sep.outputs['Z'], ang.inputs[0]); nt.links.new(sep.outputs['X'], ang.inputs[1])
    comb = nt.nodes.new('ShaderNodeCombineXYZ')
    ang_sc = nt.nodes.new('ShaderNodeMath'); ang_sc.operation = 'MULTIPLY'; ang_sc.inputs[1].default_value = 14.0
    nt.links.new(ang.outputs['Value'], ang_sc.inputs[0]); nt.links.new(ang_sc.outputs['Value'], comb.inputs['X'])
    rad_sc = nt.nodes.new('ShaderNodeMath'); rad_sc.operation = 'MULTIPLY'; rad_sc.inputs[1].default_value = 4.5
    nt.links.new(r_xz.outputs['Value'], rad_sc.inputs[0]); nt.links.new(rad_sc.outputs['Value'], comb.inputs['Y'])

    fiber_noise = nt.nodes.new('ShaderNodeTexNoise')
    fiber_noise.inputs['Scale'].default_value = 2.8
    fiber_noise.inputs['Detail'].default_value = 12.0
    fiber_noise.inputs['Roughness'].default_value = 0.72
    nt.links.new(comb.outputs['Vector'], fiber_noise.inputs['Vector'])

    r_iris_u = nt.nodes.new('ShaderNodeMapRange'); r_iris_u.clamp = True
    r_iris_u.inputs['From Min'].default_value = 0.0; r_iris_u.inputs['From Max'].default_value = 0.475
    nt.links.new(r_xz.outputs['Value'], r_iris_u.inputs['Value'])

    iris_ramp = nt.nodes.new('ShaderNodeValToRGB')
    el = iris_ramp.color_ramp.elements
    el[0].position = 0.0; el[0].color = hex_rgba('#010203')
    el[1].position = 0.36; el[1].color = hex_rgba('#010203')
    e2 = iris_ramp.color_ramp.elements.new(0.42); e2.color = hex_rgba('#2c4b42')  # subtle dark olive-teal inner ring (eoc_p1!)
    e3 = iris_ramp.color_ramp.elements.new(0.58); e3.color = hex_rgba('#5ebad9')  # piercing glacial-blue iris (ref_03!)
    e4 = iris_ramp.color_ramp.elements.new(0.84); e4.color = hex_rgba('#1b4f6b')
    e5 = iris_ramp.color_ramp.elements.new(0.96); e5.color = hex_rgba('#071620')
    nt.links.new(r_iris_u.outputs['Result'], iris_ramp.inputs['Fac'])

    fiber_ramp = nt.nodes.new('ShaderNodeValToRGB')
    fiber_ramp.color_ramp.elements[0].position = 0.25; fiber_ramp.color_ramp.elements[0].color = hex_rgba('#335061')
    fiber_ramp.color_ramp.elements[1].position = 0.78; fiber_ramp.color_ramp.elements[1].color = hex_rgba('#ffffff')
    nt.links.new(fiber_noise.outputs['Fac'], fiber_ramp.inputs['Fac'])

    iris_col = nt.nodes.new('ShaderNodeMix'); iris_col.data_type = 'RGBA'; iris_col.blend_type = 'MULTIPLY'
    iris_col.inputs['Factor'].default_value = 0.72
    nt.links.new(iris_ramp.outputs['Color'], iris_col.inputs[6])
    nt.links.new(fiber_ramp.outputs['Color'], iris_col.inputs[7])

    # --- B. SCLERA (pale lunar-compatible flank + dense crimson veins + dark back ONLY past Y > +0.55!) ---
    n_warp = nt.nodes.new('ShaderNodeTexNoise')
    n_warp.inputs['Scale'].default_value = 4.6; n_warp.inputs['Detail'].default_value = 8.0
    nt.links.new(tc.outputs['Object'], n_warp.inputs['Vector'])

    mix_vec = nt.nodes.new('ShaderNodeMix'); mix_vec.data_type = 'VECTOR'; mix_vec.inputs['Factor'].default_value = 0.24
    nt.links.new(tc.outputs['Object'], mix_vec.inputs[4]); nt.links.new(n_warp.outputs['Color'], mix_vec.inputs[5])

    v1 = nt.nodes.new('ShaderNodeTexVoronoi'); v1.feature = 'DISTANCE_TO_EDGE'; v1.inputs['Scale'].default_value = 5.4
    nt.links.new(mix_vec.outputs[1], v1.inputs['Vector'])
    v1_ramp = nt.nodes.new('ShaderNodeValToRGB')
    v1_ramp.color_ramp.elements[0].position = 0.0; v1_ramp.color_ramp.elements[0].color = (1, 1, 1, 1)
    v1_ramp.color_ramp.elements[1].position = 0.095; v1_ramp.color_ramp.elements[1].color = (0, 0, 0, 1)
    nt.links.new(v1.outputs['Distance'], v1_ramp.inputs['Fac'])

    # Subdue veins on pale flank during full-moon disguise (keeps faint lunar-maria look in S02, pops in S04a flashlight!)
    vein_strength = nt.nodes.new('ShaderNodeMapRange'); vein_strength.clamp = True
    vein_strength.inputs['From Min'].default_value = 0.0; vein_strength.inputs['From Max'].default_value = 1.0
    vein_strength.inputs['To Min'].default_value = 0.92; vein_strength.inputs['To Max'].default_value = 0.22
    nt.links.new(val_disguise.outputs[0], vein_strength.inputs['Value'])

    vein_mask = nt.nodes.new('ShaderNodeMath'); vein_mask.operation = 'MULTIPLY'
    nt.links.new(v1_ramp.outputs['Color'], vein_mask.inputs[0])
    nt.links.new(vein_strength.outputs['Result'], vein_mask.inputs[1])

    n_mottle = nt.nodes.new('ShaderNodeTexNoise')
    n_mottle.inputs['Scale'].default_value = 6.2; n_mottle.inputs['Detail'].default_value = 9.0
    nt.links.new(tc.outputs['Object'], n_mottle.inputs['Vector'])

    base_sclera = nt.nodes.new('ShaderNodeValToRGB')
    base_sclera.color_ramp.elements[0].position = 0.24; base_sclera.color_ramp.elements[0].color = hex_rgba('#b5b3ad')
    base_sclera.color_ramp.elements[1].position = 0.78; base_sclera.color_ramp.elements[1].color = hex_rgba('#dfdcdc')
    nt.links.new(n_mottle.outputs['Fac'], base_sclera.inputs['Fac'])

    # Push dark crimson back flesh to Y in [+0.55, +0.92] so 118° side looks like pale full moon!
    rear_mask = nt.nodes.new('ShaderNodeMapRange'); rear_mask.clamp = True
    rear_mask.inputs['From Min'].default_value = 0.55; rear_mask.inputs['From Max'].default_value = 0.92
    rear_mask.inputs['To Min'].default_value = 0.0; rear_mask.inputs['To Max'].default_value = 0.92
    nt.links.new(sep.outputs['Y'], rear_mask.inputs['Value'])

    mix_back = nt.nodes.new('ShaderNodeMix'); mix_back.data_type = 'RGBA'
    nt.links.new(rear_mask.outputs['Result'], mix_back.inputs['Factor'])
    nt.links.new(base_sclera.outputs['Color'], mix_back.inputs[6])
    mix_back.inputs[7].default_value = hex_rgba('#4f0a0e')

    sclera_col = nt.nodes.new('ShaderNodeMix'); sclera_col.data_type = 'RGBA'
    nt.links.new(vein_mask.outputs['Value'], sclera_col.inputs['Factor'])
    nt.links.new(mix_back.outputs[2], sclera_col.inputs[6])
    sclera_col.inputs[7].default_value = hex_rgba('#7a070b')

    final_col = nt.nodes.new('ShaderNodeMix'); final_col.data_type = 'RGBA'
    nt.links.new(is_iris.outputs['Value'], final_col.inputs['Factor'])
    nt.links.new(sclera_col.outputs[2], final_col.inputs[6])
    nt.links.new(iris_col.outputs[2], final_col.inputs[7])
    nt.links.new(final_col.outputs[2], bsdf.inputs['Base Color'])

    # Emission: pale hazy moonlight self-glow when disguised (0.26 -> 0.0), eerie blue iris glow when revealed!
    moon_emit_col = nt.nodes.new('ShaderNodeMix'); moon_emit_col.data_type = 'RGBA'
    nt.links.new(val_disguise.outputs[0], moon_emit_col.inputs['Factor'])
    nt.links.new(iris_col.outputs[2], moon_emit_col.inputs[6])
    moon_emit_col.inputs[7].default_value = hex_rgba('#c7d4d9')

    # When disguised=1 -> entire sphere emits 0.24 pale lunar glow; when disguised=0 -> only iris emits 0.45
    emit_str_disg = nt.nodes.new('ShaderNodeMath'); emit_str_disg.operation = 'MULTIPLY'; emit_str_disg.inputs[1].default_value = 0.26
    nt.links.new(val_disguise.outputs[0], emit_str_disg.inputs[0])

    iris_em_only = nt.nodes.new('ShaderNodeMath'); iris_em_only.operation = 'MULTIPLY'
    nt.links.new(is_iris.outputs['Value'], iris_em_only.inputs[0])
    nt.links.new(inv_disguise.outputs['Value'], iris_em_only.inputs[1])
    iris_em_scaled = nt.nodes.new('ShaderNodeMath'); iris_em_scaled.operation = 'MULTIPLY'; iris_em_scaled.inputs[1].default_value = 0.45
    nt.links.new(iris_em_only.outputs['Value'], iris_em_scaled.inputs[0])

    emit_total = nt.nodes.new('ShaderNodeMath'); emit_total.operation = 'ADD'
    nt.links.new(emit_str_disg.outputs['Value'], emit_total.inputs[0])
    nt.links.new(iris_em_scaled.outputs['Value'], emit_total.inputs[1])

    nt.links.new(moon_emit_col.outputs[2], bsdf.inputs['Emission Color'])
    nt.links.new(emit_total.outputs['Value'], bsdf.inputs['Emission Strength'])

    # Roughness & Wet Coat: matte lunar surface when disguised -> wet glossy eyeball when flashlight hits (ref_02!)
    r_map = nt.nodes.new('ShaderNodeMapRange'); r_map.clamp = True
    r_map.inputs['From Min'].default_value = 0.0; r_map.inputs['From Max'].default_value = 1.0
    r_map.inputs['To Min'].default_value = 0.14; r_map.inputs['To Max'].default_value = 0.65
    nt.links.new(val_disguise.outputs[0], r_map.inputs['Value'])
    nt.links.new(r_map.outputs['Result'], bsdf.inputs['Roughness'])

    if 'Coat Weight' in bsdf.inputs:
        c_map = nt.nodes.new('ShaderNodeMapRange'); c_map.clamp = True
        c_map.inputs['From Min'].default_value = 0.0; c_map.inputs['From Max'].default_value = 1.0
        c_map.inputs['To Min'].default_value = 1.0; c_map.inputs['To Max'].default_value = 0.45
        nt.links.new(val_disguise.outputs[0], c_map.inputs['Value'])
        nt.links.new(c_map.outputs['Result'], bsdf.inputs['Coat Weight'])
        bsdf.inputs['Coat Roughness'].default_value = 0.032

    if 'Subsurface Weight' in bsdf.inputs:
        bsdf.inputs['Subsurface Weight'].default_value = 0.26
        if 'Subsurface Scale' in bsdf.inputs:
            bsdf.inputs['Subsurface Scale'].default_value = 0.18
        if 'Subsurface Radius' in bsdf.inputs:
            bsdf.inputs['Subsurface Radius'].default_value = (1.0, 0.22, 0.14)

    bump = nt.nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = 0.55
    bump.inputs['Distance'].default_value = 0.05
    nt.links.new(vein_mask.outputs['Value'], bump.inputs['Height'])
    nt.links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])
    return mat


def build_eoc_v2_phase1(name, radius, mat_eye, mat_flesh, col):
    """Build clean spherical Phase 1 Eye with tucked/unfurlable tendrils child (`EoC_Phase1_Tendrils`)."""
    root = bpy.data.objects.new(name, None)
    link_obj(root, col)

    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=72, v_segments=48, radius=1.0)
    bmesh.ops.rotate(bm, verts=bm.verts[:], cent=(0, 0, 0), matrix=Matrix.Rotation(math.radians(90.0), 3, 'X'))
    for v in bm.verts:
        r_xz = math.hypot(v.co.x, v.co.z)
        if v.co.y < -0.5 and r_xz < 0.46:
            u = max(0.0, 1.0 - (r_xz / 0.46) ** 2)
            v.co.y -= 0.055 * u
        else:
            # Keep clean round silhouette for moon disguise; subtle micro organic lumpiness
            v.co *= (1.0 + 0.008 * math.sin(v.co.x * 6.0 + v.co.y * 5.0))
    mesh_e = bpy.data.meshes.new(name + '_EyeballMesh')
    bm.to_mesh(mesh_e)
    bm.free()
    obj_e = bpy.data.objects.new(name + '_Eyeball', mesh_e)
    obj_e.data.materials.append(mat_eye)
    set_smooth(obj_e)
    obj_e.parent = root
    link_obj(obj_e, col)

    # Rear tendrils rooted tightly within theta in [0.08, 0.52] around +Y so tucked scale=0.12 hides them 100%!
    rng = random.Random(77)
    bm_t = bmesh.new()
    for _ in range(20):
        phi = rng.uniform(0, 2 * math.pi)
        theta = rng.uniform(0.08, 0.52)
        rx = math.sin(theta) * math.cos(phi) * 0.90
        rz = math.sin(theta) * math.sin(phi) * 0.90
        ry = math.cos(theta) * 0.86
        length = rng.uniform(1.3, 2.5)
        r_root = rng.uniform(0.08, 0.14)
        n_steps, n_sides = 14, 8
        wf, wa, ph = rng.uniform(1.8, 3.2), rng.uniform(0.18, 0.38), rng.uniform(0, 6.28)
        splay = rng.uniform(0.28, 0.72)
        pts, rads = [], []
        for s in range(n_steps + 1):
            t = s / n_steps
            pts.append(Vector((
                rx * (1 + splay * t) + math.sin(t * wf * math.pi + ph) * wa * t,
                ry + length * t,
                rz * (1 + splay * t) + math.cos(t * wf * math.pi + ph * 0.7) * wa * 0.7 * t - 0.22 * (t ** 1.6),
            )))
            rads.append(max(0.008, r_root * ((1 - t) ** 0.78)))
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
    mesh_t = bpy.data.meshes.new(name + '_TendrilsMesh')
    bm_t.to_mesh(mesh_t)
    bm_t.free()
    obj_t = bpy.data.objects.new(name + '_Tendrils', mesh_t)
    obj_t.data.materials.append(mat_flesh)
    set_smooth(obj_t)
    obj_t.parent = root
    link_obj(obj_t, col)

    root.scale = (radius, radius, radius)
    return root, obj_t


def aim_obj_at(obj, target, track='-Z', up='Y'):
    direction = Vector(target) - obj.location
    obj.rotation_mode = 'XYZ'
    obj.rotation_euler = direction.to_track_quat(track, up).to_euler('XYZ')


def add_clamped_spot(name, energy, color, loc, target, spot_deg=24.0, spot_blend=0.55,
                     soft_size=0.08, falloff_smooth=0.90, col=None, parent=None):
    """Spotlight with Cycles LightFalloff Smooth clamp (CRITICAL: ld.energy = 1.0 so LightFalloff controls exact Watts!)."""
    ld = bpy.data.lights.new(name, type='SPOT')
    ld.energy = 1.0  # NEVER multiply by energy twice when Emission uses LightFalloff!
    rgba = hex_rgba(color)
    ld.color = (rgba[0], rgba[1], rgba[2])
    ld.spot_size = math.radians(spot_deg)
    ld.spot_blend = spot_blend
    ld.shadow_soft_size = soft_size

    # Cycles LightFalloff node clamp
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


def main():
    t0 = time.time()
    clear_scene()
    scene = bpy.context.scene
    configure_cycles_metal(scene, width=1920, height=1080, samples=64)
    make_night_world(scene)

    col_terrain = ensure_col('01_Terrain_Road')
    col_trees = ensure_col('02_Forest_FirTrees')
    col_foliage = ensure_col('03_Undergrowth_Ferns')
    col_struct = ensure_col('04_Bridge_Cabin_Pole')
    col_lights = ensure_col('05_Lighting_Fog_Cams')
    col_boss = ensure_col('06_EyeOfCthulhu')

    # --- Materials (ALL 2K CC0 PBR!) ---
    mat_terrain = make_wet_forest_terrain_mat()
    mat_plank_light = make_cc0_pbr_mat('BridgePlanks_CC0', 'brown_planks_09', scale=(0.45, 0.45, 0.45),
                                       rough_mult=0.82, color_mult=(0.78, 0.76, 0.72), normal_strength=1.15)
    mat_timber_dark = make_cc0_pbr_mat('TimberDark_CC0', 'dark_wooden_planks', scale=(0.42, 0.42, 0.42),
                                       rough_mult=0.88, color_mult=(0.68, 0.66, 0.62), normal_strength=1.2)
    mat_cabin_wood = make_cc0_pbr_mat('CabinLogs_CC0', 'pine_bark', scale=(0.55, 0.55, 0.55),
                                      rough_mult=0.88, color_mult=(0.45, 0.42, 0.38), normal_strength=1.25)
    mat_roof = make_cc0_pbr_mat('CabinRoof_CC0', 'rusty_corrugated_iron', scale=(0.65, 0.65, 0.65),
                                rough_mult=0.75, color_mult=(0.52, 0.56, 0.60), metallic=0.55, normal_strength=1.1)
    mat_rust = make_cc0_pbr_mat('RustedSteel_CC0', 'rusty_metal_02', scale=(0.8, 0.8, 0.8),
                                rough_mult=0.82, color_mult=(0.55, 0.52, 0.50), metallic=0.78, normal_strength=1.0)
    mat_char = bpy.data.materials.new('TorchCharHead')
    mat_char.node_tree.nodes.get('Principled BSDF').inputs['Base Color'].default_value = hex_rgba('#14100d')
    mat_char.node_tree.nodes.get('Principled BSDF').inputs['Roughness'].default_value = 0.92

    mat_warm_interior = make_emissive_mat('CabinWarmInterior', '#ff9b3d', strength=11.0)
    mat_warm_porch = make_emissive_mat('CabinWarmPorchBulb', '#ff9b3d', strength=4.0)
    mat_lamp_cold = make_emissive_mat('FloodlightBulb', '#d0f2ec', strength=35.0)
    mat_cloud = make_cloud_wisp_mat('NightCloudWisp')

    mat_eoc_boss = make_eoc_v2_disguisable_mat('EoC_V2_Boss_Mat', lunar_disguise=1.0)
    mat_flesh = bpy.data.materials.new('EoC_Flesh_Wet')
    fb = mat_flesh.node_tree.nodes.get('Principled BSDF')
    fb.inputs['Base Color'].default_value = hex_rgba('#4a080c')
    fb.inputs['Roughness'].default_value = 0.22
    if 'Coat Weight' in fb.inputs:
        fb.inputs['Coat Weight'].default_value = 0.95

    mat_pine_bark = make_cc0_pbr_mat('PNW_FirBark_CC0', 'pine_bark', scale=(1.1, 1.1, 0.55),
                                     rough_mult=0.92, color_mult=(0.42, 0.40, 0.37), normal_strength=1.9)

    # --- Build Master Environment ---
    build_terrain(col_terrain, mat_terrain)
    populate_photoreal_forest_and_undergrowth(col_trees, col_foliage, mat_pine_bark)
    bridge_root = build_wooden_skybridge_140m(col_struct, mat_plank_light, mat_timber_dark, mat_char)
    porch_loc, side_win_loc, flood_loc = build_ranger_cabin_and_pole(
        col_struct, mat_cabin_wood, mat_timber_dark, mat_roof, mat_rust,
        mat_warm_interior, mat_warm_porch, mat_lamp_cold
    )

    # Enlarged Volumetric Fog Domain (Z in [-12, +96] -> ZERO sky ceiling cut bug!)
    bm_fog = bmesh.new()
    bmesh.ops.create_cube(bm_fog, size=1.0)
    mesh_fog = bpy.data.meshes.new('MistDomainMesh')
    bm_fog.to_mesh(mesh_fog)
    bm_fog.free()
    fog_obj = bpy.data.objects.new('ValleyMistDomain', mesh_fog)
    fog_obj.location = (0.0, 52.0, 42.0)
    fog_obj.scale = (180.0, 165.0, 108.0)
    fog_obj.data.materials.append(make_fog_material(density=0.0150))
    link_obj(fog_obj, col_lights)

    # --- Build Disguised "Full Moon" (EoC Phase 1) + 2 Drifting Cloud Veils ---
    eoc_p1, eoc_tendrils = build_eoc_v2_phase1('EoC_Phase1', radius=7.6,
                                               mat_eye=mat_eoc_boss, mat_flesh=mat_flesh, col=col_boss)
    # High enough (Z=43.5) to stay 100% hidden ABOVE the frame in S02a (zero early spoiler!), monumental when tilting up in S02b!
    moon_pos = Vector((-1.2, 65.0, 43.5))
    eoc_p1.location = moon_pos
    eoc_tendrils.scale = (0.12, 0.08, 0.12)

    # 2 semi-transparent drifting cloud planes in front of the fake moon (y=53m & y=58m)
    for ci, (cy, cz, sx, sz) in enumerate([(53.0, 41.5, 34.0, 15.0), (58.0, 44.2, 40.0, 17.0)]):
        bm_c = bmesh.new()
        bmesh.ops.create_grid(bm_c, x_segments=1, y_segments=1, size=0.5)
        bm_c.loops.layers.uv.verify()
        uv_layer = bm_c.loops.layers.uv.active
        for f in bm_c.faces:
            for l in f.loops:
                l[uv_layer].uv = (l.vert.co.x + 0.5, l.vert.co.y + 0.5)
        for v in bm_c.verts:
            v.co = Vector((v.co.x * sx, 0.0, v.co.y * sz))
        cm = bpy.data.meshes.new(f'CloudVeilMesh_{ci}')
        bm_c.to_mesh(cm)
        bm_c.free()
        co = bpy.data.objects.new(f'CloudVeil_{ci}', cm)
        co.location = (-1.2 + ci * 2.5, cy, cz)
        co.data.materials.append(mat_cloud)
        link_obj(co, col_lights)

    # --- Cameras & Lighting ---
    # S02 BODYCAM-02: exact ref_01 framing — wet puddle road bottom 40%, wooden skybridge upper-middle 1/3, moon hidden above!
    cam_y = 4.4
    cam_x = road_center_x(cam_y)
    cam_z = terrain_height(cam_x, cam_y) + 1.52

    cam_data = bpy.data.cameras.new('BODYCAM_02')
    cam_data.lens = 24.0
    cam_data.clip_start = 0.08
    cam_data.clip_end = 500.0
    cam_data.dof.use_dof = False
    cam = bpy.data.objects.new('BODYCAM_02', cam_data)
    cam.location = (cam_x, cam_y, cam_z)
    aim_obj_at(cam, (road_center_x(16.2) + 0.15, 16.2, 2.75), track='-Z', up='Y')
    link_obj(cam, col_lights)
    scene.camera = cam

    # Also build fixed CAM-04 Watchtower camera (ready for S06/S07!)
    c4_data = bpy.data.cameras.new('CAM_04_Watchtower')
    c4_data.lens = 24.0
    c4_data.clip_end = 500.0
    cam4 = bpy.data.objects.new('CAM_04_Watchtower', c4_data)
    cam4.location = (-5.2, 6.0, 9.8)
    aim_obj_at(cam4, (2.5, 22.0, 4.5), track='-Z', up='Y')
    link_obj(cam4, col_lights)

    # Diagonal 118-deg moon disguise angle relative to BODYCAM-02!
    aim_dir = (cam.location - eoc_p1.location).normalized()
    base_q = aim_dir.to_track_quat('-Y', 'Z')
    disguise_q = base_q @ Euler((math.radians(48.0), 0.0, math.radians(108.0)), 'XYZ').to_quaternion()
    eoc_p1.rotation_mode = 'XYZ'
    eoc_p1.rotation_euler = disguise_q.to_euler('XYZ')

    # Ambient PNW Moonlight (rich legible dark PNW night blue-teal shadows!)
    add_light('PNW_MoonlightSun', 'SUN', energy=0.58, color='#82aec7',
              loc=moon_pos, target=(0.0, 14.0, 0.0), size=5.5, col=col_lights)

    # Subtle warm glow around right-midground cabin window (ref_01 right background!)
    add_light('CabinWindowSpill', 'POINT', energy=140.0, color='#ff9436',
              loc=side_win_loc, size=0.45, col=col_lights)
    add_light('CabinPorchSpill', 'POINT', energy=70.0, color='#ff9436',
              loc=porch_loc, size=0.35, col=col_lights)

    # Watchtower security floodlight (subtle/distant in S02, bright in S06!)
    add_clamped_spot('SecurityFloodSpot', energy=2500.0, color='#bce6e0',
                     loc=flood_loc, target=(2.0, 22.0, 1.0), spot_deg=56.0, spot_blend=0.55,
                     soft_size=0.25, falloff_smooth=2.5, col=col_lights)

    # --- S02 DUAL OFF-CAMERA FLASHLIGHTS (CALIBRATED FOR 0.015 VOLUMETRIC MIST — EXACT ref_01 BEAMS!) ---
    # 1. Player's Left-Hand Warm-White Flashlight (5000K): golden volumetric shaft sweeping wet mud puddles & left ferns!
    p_torch_loc = Vector((cam_x - 0.92, cam_y + 0.85, cam_z - 0.56))
    player_hot = add_clamped_spot(
        'PlayerTorch_WarmHot', energy=26500.0, color='#ffebd0',
        loc=p_torch_loc, target=(road_center_x(10.5) - 0.15, 10.5, terrain_height(0, 10.5) + 0.10),
        spot_deg=24.0, spot_blend=0.60, soft_size=0.07, falloff_smooth=1.5, col=col_lights
    )
    player_spill = add_clamped_spot(
        'PlayerTorch_WarmSpill', energy=5200.0, color='#ffe0ba',
        loc=p_torch_loc, target=(road_center_x(9.0) - 0.10, 9.0, terrain_height(0, 9.0) + 0.15),
        spot_deg=54.0, spot_blend=0.85, soft_size=0.12, falloff_smooth=1.8, col=col_lights
    )

    # 2. Colleague's Right-Side Cold-White Tactical Flashlight (6500K): soft natural edge lighting the wooden bridge underside!
    c_torch_loc = Vector((cam_x + 1.55, cam_y + 1.05, cam_z - 0.35))
    coll_hot = add_clamped_spot(
        'ColleagueTorch_ColdHot', energy=78000.0, color='#d4eeff',
        loc=c_torch_loc, target=(-0.2, 16.0, bridge_root.location.z - 0.12),
        spot_deg=18.0, spot_blend=0.72, soft_size=0.09, falloff_smooth=2.2, col=col_lights
    )
    coll_spill = add_clamped_spot(
        'ColleagueTorch_ColdSpill', energy=9800.0, color='#b8dcf5',
        loc=c_torch_loc, target=(0.2, 16.0, bridge_root.location.z - 0.35),
        spot_deg=42.0, spot_blend=0.88, soft_size=0.14, falloff_smooth=2.4, col=col_lights
    )

    # Save master scene before lookdev renders!
    bpy.ops.wm.save_as_mainfile(filepath=MASTER_BLEND)
    print(f"[SCENE] Saved master scene ({time.time() - t0:.1f}s) -> {MASTER_BLEND}")

    # ==========================================================================
    # LOOKDEV STILL A: S02a (0:04.5) — Wooden Skybridge Foreshadowing (align ref_01!)
    # ==========================================================================
    t1 = time.time()
    print("[S02a] Rendering S02a Wooden Skybridge Lookdev (ref_01 target)...")
    scene.render.filepath = os.path.join(S02_DIR, 's02a_bridge_raw.png')
    bpy.ops.render.render(write_still=True)
    print(f"[S02a] Done in {time.time() - t1:.1f}s")

    # ==========================================================================
    # LOOKDEV STILL B: S02b (0:11.5) — Walking Forward Under Bridge + Tilting Up to Fake Moon (align ref_02!)
    # ==========================================================================
    t2 = time.time()
    print("[S02b] Rendering S02b Fake Moon & Flashlight Glint Lookdev (ref_02 target)...")
    cam2_y = 22.8
    cam2_x = road_center_x(cam2_y)
    cam2_z = terrain_height(cam2_x, cam2_y) + 1.42
    cam.location = (cam2_x, cam2_y, cam2_z)
    # Tilt sharply UP to lock the monumental moon inside the fir canopy gap (exact ref_02!)
    aim_obj_at(cam, (moon_pos.x, moon_pos.y, moon_pos.z - 4.2), track='-Z', up='Y')

    # Soft-edged tactical beam slices from bottom-right onto lower wet sclera + glistening hotspot!
    c2_loc = Vector((cam2_x + 1.12, cam2_y + 0.92, cam2_z - 0.38))
    coll_hot.location = c2_loc
    coll_spill.location = c2_loc
    aim_obj_at(coll_hot, moon_pos + Vector((-0.5, 0.0, -3.2)), track='-Z', up='Y')
    aim_obj_at(coll_spill, moon_pos + Vector((-0.5, 0.0, -3.2)), track='-Z', up='Y')
    coll_hot.data.spot_size = math.radians(17.5)
    coll_hot.data.spot_blend = 0.80  # Soft organic flashlight beam falloff on curved eyeball (ref_02!)
    for n in coll_hot.data.node_tree.nodes:
        if n.type == 'LIGHT_FALLOFF':
            n.inputs['Strength'].default_value = 340000.0
            n.inputs['Smooth'].default_value = 7.5
    for n in coll_spill.data.node_tree.nodes:
        if n.type == 'LIGHT_FALLOFF':
            n.inputs['Strength'].default_value = 9500.0
            n.inputs['Smooth'].default_value = 3.8
    # Upper-right crisp moonlight rim on the sphere so it has subtle eerie lunar edge glow (ref_02!)
    add_clamped_spot('MoonUpperRim', energy=95000.0, color='#a8cce0',
                     loc=moon_pos + Vector((14.0, -8.0, 12.0)), target=moon_pos,
                     spot_deg=55.0, spot_blend=0.75, soft_size=3.0, falloff_smooth=5.0, col=col_lights)

    player_hot.location = Vector((cam2_x - 0.85, cam2_y + 0.65, cam2_z - 0.55))
    aim_obj_at(player_hot, (cam2_x - 2.5, cam2_y + 12.0, cam2_z - 0.6), track='-Z', up='Y')

    # 78-deg angle for ref_02 (pale giant moon with faint crimson veins & wet glint right where flashlight hits!)
    aim_dir2 = (cam.location - eoc_p1.location).normalized()
    base_q2 = aim_dir2.to_track_quat('-Y', 'Z')
    eoc_p1.rotation_euler = (base_q2 @ Euler((math.radians(28.0), 0.0, math.radians(82.0)), 'XYZ').to_quaternion()).to_euler('XYZ')
    mat_eoc_boss.node_tree.nodes['LUNAR_DISGUISE'].outputs[0].default_value = 0.34

    scene.render.filepath = os.path.join(S02_DIR, 's02b_moon_raw.png')
    bpy.ops.render.render(write_still=True)
    print(f"[S02b] Done in {time.time() - t2:.1f}s (total {time.time() - t0:.1f}s)")


if __name__ == '__main__':
    main()
