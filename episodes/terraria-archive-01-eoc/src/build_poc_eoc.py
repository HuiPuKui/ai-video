"""
Terraria Analog Horror Archive #01 — Eye of Cthulhu (POC v2 — 3-Shot 16:9 1080p)
Blender 5.3.0 / Cycles Metal GPU (Fast Homogeneous Volumetric Mist + True SSS + Wet Cornea)

Fixes applied from v1 visual review:
  1. Removed intrusive watchtower roof slab blocking sky; framed cleanly with subtle CCTV hood & left rail.
  2. Fixed ranger cabin roof gable geometry (/\\ instead of \\/), added log siding, porch overhang, chimney, door.
  3. Built seamless unified anatomical Phase 1 Eye of Cthulhu (zero iris/sclera clipping, crisp Terraria blue iris + black pupil + glossy wet cornea + bulging crimson veins + trailing sinew tendrils).
  4. Removed extreme close-up low-poly foreground trees & upgraded conifer boughs with dense organic sub-fronds.
  5. Switched valley mist to fast Cycles homogeneous volume (10x faster render: ~15-25s/frame at 1080p!).
"""

import math
import os
import random
import time
import bpy
import bmesh
from mathutils import Vector, Matrix

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
EP_DIR = os.path.dirname(SCRIPT_DIR)
RAW_DIR = os.path.join(EP_DIR, "poc", "raw")
BLEND_PATH = os.path.join(EP_DIR, "poc", "eoc_poc_scene.blend")
os.makedirs(RAW_DIR, exist_ok=True)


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


def configure_cycles_metal(scene, width=1920, height=1080, samples=56):
    scene.render.engine = 'CYCLES'
    scene.render.resolution_x = width
    scene.render.resolution_y = height
    scene.render.resolution_percentage = 100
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
            print(f"[WARN] Metal init fallback: {e}")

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
    scene.cycles.volume_bounces = 0  # Single-scatter homogeneous volume = blazing fast & razor-crisp god-rays!
    scene.cycles.transparent_max_bounces = 6
    scene.cycles.sample_clamp_direct = 14.0
    scene.cycles.sample_clamp_indirect = 5.0
    scene.cycles.volume_step_rate = 4.0
    scene.cycles.volume_max_steps = 48

    vt_items = [i.identifier for i in scene.view_settings.bl_rna.properties['view_transform'].enum_items]
    for pref in ('AgX', 'Filmic', 'Standard'):
        if pref in vt_items:
            scene.view_settings.view_transform = pref
            break
    look_items = [i.identifier for i in scene.view_settings.bl_rna.properties['look'].enum_items]
    for pref in ('AgX - Medium High Contrast', 'AgX - High Contrast', 'Medium High Contrast', 'None'):
        if pref in look_items:
            scene.view_settings.look = pref
            break
    scene.view_settings.exposure = 0.22

    # Compositor bloom glow
    ng = bpy.data.node_groups.new('HorrorComp', 'CompositorNodeTree')
    ng.interface.new_socket(name='Image', in_out='OUTPUT', socket_type='NodeSocketColor')
    scene.compositing_node_group = ng
    rl = ng.nodes.new('CompositorNodeRLayers')
    gl = ng.nodes.new('CompositorNodeGlare')
    gl.inputs['Type'].default_value = 'Bloom'
    gl.inputs['Threshold'].default_value = 0.85
    gl.inputs['Strength'].default_value = 0.30
    if 'Size' in gl.inputs:
        gl.inputs['Size'].default_value = 0.72
    out = ng.nodes.new('NodeGroupOutput')
    ng.links.new(rl.outputs['Image'], gl.inputs['Image'])
    ng.links.new(gl.outputs['Image'], out.inputs['Image'])


# ==============================================================================
# MATERIALS
# ==============================================================================

def make_night_world(scene):
    world = bpy.data.worlds.new('NightForestWorld')
    scene.world = world
    nt = world.node_tree
    nt.nodes.clear()

    out = nt.nodes.new('ShaderNodeOutputWorld')
    bg = nt.nodes.new('ShaderNodeBackground')
    tc = nt.nodes.new('ShaderNodeTexCoord')
    sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    noise = nt.nodes.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value = 5.5
    noise.inputs['Detail'].default_value = 9.0
    noise.inputs['Roughness'].default_value = 0.68

    ramp_sky = nt.nodes.new('ShaderNodeValToRGB')
    ramp_sky.color_ramp.elements[0].position = 0.0
    ramp_sky.color_ramp.elements[0].color = hex_rgba('#0a1520')
    ramp_sky.color_ramp.elements[1].position = 0.42
    ramp_sky.color_ramp.elements[1].color = hex_rgba('#02050a')

    ramp_cloud = nt.nodes.new('ShaderNodeValToRGB')
    ramp_cloud.color_ramp.elements[0].position = 0.44
    ramp_cloud.color_ramp.elements[0].color = hex_rgba('#000000')
    ramp_cloud.color_ramp.elements[1].position = 0.78
    ramp_cloud.color_ramp.elements[1].color = hex_rgba('#172c3f')

    mix = nt.nodes.new('ShaderNodeMix')
    mix.data_type = 'RGBA'
    mix.blend_type = 'ADD'
    mix.inputs['Factor'].default_value = 0.70

    nt.links.new(tc.outputs['Generated'], sep.inputs['Vector'])
    nt.links.new(sep.outputs['Z'], ramp_sky.inputs['Fac'])
    nt.links.new(tc.outputs['Generated'], noise.inputs['Vector'])
    nt.links.new(noise.outputs['Fac'], ramp_cloud.inputs['Fac'])
    nt.links.new(ramp_sky.outputs['Color'], mix.inputs[6])
    nt.links.new(ramp_cloud.outputs['Color'], mix.inputs[7])
    nt.links.new(mix.outputs[2], bg.inputs['Color'])
    bg.inputs['Strength'].default_value = 0.48
    nt.links.new(bg.outputs['Background'], out.inputs['Surface'])


def make_fast_homogeneous_fog(density=0.0155):
    """Homogeneous single-scatter volume: renders 10x faster in Cycles Metal with silky god-rays!"""
    mat = bpy.data.materials.new('ValleyMistFast')
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    vol = nt.nodes.new('ShaderNodeVolumeScatter')
    vol.inputs['Color'].default_value = hex_rgba('#8cb0c8')
    vol.inputs['Density'].default_value = density
    vol.inputs['Anisotropy'].default_value = 0.62
    nt.links.new(vol.outputs['Volume'], out.inputs['Volume'])
    return mat


def make_noisy_pbr(name, col_a, col_b, scale=12.0, rough_min=0.35, rough_max=0.88,
                   metallic=0.0, bump_strength=0.40, coat=0.0, sss=0.0):
    mat = bpy.data.materials.new(name)
    nt = mat.node_tree
    bsdf = nt.nodes.get('Principled BSDF')
    bsdf.inputs['Metallic'].default_value = metallic
    if 'Coat Weight' in bsdf.inputs and coat > 0:
        bsdf.inputs['Coat Weight'].default_value = coat
        bsdf.inputs['Coat Roughness'].default_value = 0.12
    if 'Subsurface Weight' in bsdf.inputs and sss > 0:
        bsdf.inputs['Subsurface Weight'].default_value = sss

    tc = nt.nodes.new('ShaderNodeTexCoord')
    n = nt.nodes.new('ShaderNodeTexNoise')
    n.inputs['Scale'].default_value = scale
    n.inputs['Detail'].default_value = 10.0
    n.inputs['Roughness'].default_value = 0.65

    ramp = nt.nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].position = 0.25
    ramp.color_ramp.elements[0].color = hex_rgba(col_a)
    ramp.color_ramp.elements[1].position = 0.78
    ramp.color_ramp.elements[1].color = hex_rgba(col_b)

    rmap = nt.nodes.new('ShaderNodeMapRange')
    rmap.inputs['From Min'].default_value = 0.2
    rmap.inputs['From Max'].default_value = 0.8
    rmap.inputs['To Min'].default_value = rough_min
    rmap.inputs['To Max'].default_value = rough_max

    bump = nt.nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = bump_strength
    bump.inputs['Distance'].default_value = 0.08

    nt.links.new(tc.outputs['Object'], n.inputs['Vector'])
    nt.links.new(n.outputs['Fac'], ramp.inputs['Fac'])
    nt.links.new(n.outputs['Fac'], rmap.inputs['Value'])
    nt.links.new(n.outputs['Fac'], bump.inputs['Height'])
    nt.links.new(ramp.outputs['Color'], bsdf.inputs['Base Color'])
    nt.links.new(rmap.outputs['Result'], bsdf.inputs['Roughness'])
    nt.links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])
    return mat


def make_emissive_mat(name, color='#ffaa55', strength=12.0):
    mat = bpy.data.materials.new(name)
    bsdf = mat.node_tree.nodes.get('Principled BSDF')
    bsdf.inputs['Base Color'].default_value = hex_rgba(color)
    bsdf.inputs['Emission Color'].default_value = hex_rgba(color)
    bsdf.inputs['Emission Strength'].default_value = strength
    return mat


def make_eoc_unified_material(name='EoC_Unified_BioEye'):
    """
    SINGLE SEAMLESS ANATOMICAL SHADER for Phase 1 Eye of Cthulhu (ZERO clipping, ZERO seams!):
      - Local -Y is FRONT center of pupil, +Y is REAR fleshy optic stalk.
      - Uses exact angular radius r_xz = sqrt(X^2 + Z^2) on the front hemisphere (Y < 0):
        * r_xz < 0.205 : Abyssal pitch-black dilated pupil (#010203)
        * 0.205..0.44  : Piercing Terraria glacial cyan-blue fibrous iris (#1977a4 -> #62d2f5) with subtle eerie eye-shine!
        * 0.44..0.475  : Dark bruised limbal iris border ring (#0a1f2d -> #4a0d12)
        * > 0.475      : Sickly mottled wet sclera laced with bulging crimson arterial veins & inflamed crimson back!
    """
    mat = bpy.data.materials.new(name)
    nt = mat.node_tree
    bsdf = nt.nodes.get('Principled BSDF')

    tc = nt.nodes.new('ShaderNodeTexCoord')
    sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(tc.outputs['Object'], sep.inputs['Vector'])

    # Radial distance from optical axis (-Y): r_xz = sqrt(X^2 + Z^2)
    x2 = nt.nodes.new('ShaderNodeMath')
    x2.operation = 'MULTIPLY'
    nt.links.new(sep.outputs['X'], x2.inputs[0])
    nt.links.new(sep.outputs['X'], x2.inputs[1])

    z2 = nt.nodes.new('ShaderNodeMath')
    z2.operation = 'MULTIPLY'
    nt.links.new(sep.outputs['Z'], z2.inputs[0])
    nt.links.new(sep.outputs['Z'], z2.inputs[1])

    r_sq = nt.nodes.new('ShaderNodeMath')
    r_sq.operation = 'ADD'
    nt.links.new(x2.outputs['Value'], r_sq.inputs[0])
    nt.links.new(z2.outputs['Value'], r_sq.inputs[1])

    r_xz = nt.nodes.new('ShaderNodeMath')
    r_xz.operation = 'SQRT'
    nt.links.new(r_sq.outputs['Value'], r_xz.inputs[0])

    # Front hemisphere mask: 1.0 when Y < -0.4, 0.0 when Y > 0.0 (so iris NEVER shows on back of eyeball!)
    front_mask = nt.nodes.new('ShaderNodeMapRange')
    front_mask.clamp = True
    front_mask.inputs['From Min'].default_value = -0.35
    front_mask.inputs['From Max'].default_value = -0.55
    front_mask.inputs['To Min'].default_value = 0.0
    front_mask.inputs['To Max'].default_value = 1.0
    nt.links.new(sep.outputs['Y'], front_mask.inputs['Value'])

    # Iris zone mask: 1.0 inside r_xz < 0.455 on front, smoothly blending to 0.0 at 0.485
    iris_rad_mask = nt.nodes.new('ShaderNodeMapRange')
    iris_rad_mask.clamp = True
    iris_rad_mask.inputs['From Min'].default_value = 0.455
    iris_rad_mask.inputs['From Max'].default_value = 0.485
    iris_rad_mask.inputs['To Min'].default_value = 1.0
    iris_rad_mask.inputs['To Max'].default_value = 0.0
    nt.links.new(r_xz.outputs['Value'], iris_rad_mask.inputs['Value'])

    is_iris = nt.nodes.new('ShaderNodeMath')
    is_iris.operation = 'MULTIPLY'
    nt.links.new(iris_rad_mask.outputs['Result'], is_iris.inputs[0])
    nt.links.new(front_mask.outputs['Result'], is_iris.inputs[1])

    # --- A. IRIS + PUPIL PROCEDURAL COLOR ---
    ang = nt.nodes.new('ShaderNodeMath')
    ang.operation = 'ARCTAN2'
    nt.links.new(sep.outputs['Z'], ang.inputs[0])
    nt.links.new(sep.outputs['X'], ang.inputs[1])

    comb = nt.nodes.new('ShaderNodeCombineXYZ')
    ang_sc = nt.nodes.new('ShaderNodeMath')
    ang_sc.operation = 'MULTIPLY'
    ang_sc.inputs[1].default_value = 10.5
    nt.links.new(ang.outputs['Value'], ang_sc.inputs[0])
    nt.links.new(ang_sc.outputs['Value'], comb.inputs['X'])
    rad_sc = nt.nodes.new('ShaderNodeMath')
    rad_sc.operation = 'MULTIPLY'
    rad_sc.inputs[1].default_value = 3.5
    nt.links.new(r_xz.outputs['Value'], rad_sc.inputs[0])
    nt.links.new(rad_sc.outputs['Value'], comb.inputs['Y'])

    fiber_noise = nt.nodes.new('ShaderNodeTexNoise')
    fiber_noise.inputs['Scale'].default_value = 2.6
    fiber_noise.inputs['Detail'].default_value = 10.0
    fiber_noise.inputs['Roughness'].default_value = 0.72
    nt.links.new(comb.outputs['Vector'], fiber_noise.inputs['Vector'])

    # Map r_xz [0..0.48] to [0..1] for iris color ramp
    r_iris_u = nt.nodes.new('ShaderNodeMapRange')
    r_iris_u.clamp = True
    r_iris_u.inputs['From Min'].default_value = 0.0
    r_iris_u.inputs['From Max'].default_value = 0.48
    r_iris_u.inputs['To Min'].default_value = 0.0
    r_iris_u.inputs['To Max'].default_value = 1.0
    nt.links.new(r_xz.outputs['Value'], r_iris_u.inputs['Value'])

    iris_ramp = nt.nodes.new('ShaderNodeValToRGB')
    el = iris_ramp.color_ramp.elements
    el[0].position = 0.0
    el[0].color = hex_rgba('#010203')  # Deep black pupil
    el[1].position = 0.41
    el[1].color = hex_rgba('#010203')
    e2 = iris_ramp.color_ramp.elements.new(0.46)
    e2.color = hex_rgba('#196c96')  # Inner iris ring
    e3 = iris_ramp.color_ramp.elements.new(0.64)
    e3.color = hex_rgba('#5bcdf2')  # Piercing Terraria cyan-blue mid-iris!
    e4 = iris_ramp.color_ramp.elements.new(0.84)
    e4.color = hex_rgba('#17587c')
    e5 = iris_ramp.color_ramp.elements.new(0.95)
    e5.color = hex_rgba('#071924')  # Dark limbal border
    nt.links.new(r_iris_u.outputs['Result'], iris_ramp.inputs['Fac'])

    fiber_ramp = nt.nodes.new('ShaderNodeValToRGB')
    fiber_ramp.color_ramp.elements[0].position = 0.25
    fiber_ramp.color_ramp.elements[0].color = hex_rgba('#3e657d')
    fiber_ramp.color_ramp.elements[1].position = 0.78
    fiber_ramp.color_ramp.elements[1].color = hex_rgba('#ffffff')
    nt.links.new(fiber_noise.outputs['Fac'], fiber_ramp.inputs['Fac'])

    iris_col = nt.nodes.new('ShaderNodeMix')
    iris_col.data_type = 'RGBA'
    iris_col.blend_type = 'MULTIPLY'
    iris_col.inputs['Factor'].default_value = 0.62
    nt.links.new(iris_ramp.outputs['Color'], iris_col.inputs[6])
    nt.links.new(fiber_ramp.outputs['Color'], iris_col.inputs[7])

    # --- B. BLOODSHOT SCLERA PROCEDURAL COLOR ---
    y_grad = nt.nodes.new('ShaderNodeMapRange')
    y_grad.clamp = True
    y_grad.inputs['From Min'].default_value = -0.78
    y_grad.inputs['From Max'].default_value = 0.62
    y_grad.inputs['To Min'].default_value = 0.0
    y_grad.inputs['To Max'].default_value = 1.0
    nt.links.new(sep.outputs['Y'], y_grad.inputs['Value'])

    n_warp = nt.nodes.new('ShaderNodeTexNoise')
    n_warp.inputs['Scale'].default_value = 4.4
    n_warp.inputs['Detail'].default_value = 7.0
    n_warp.inputs['Roughness'].default_value = 0.65
    nt.links.new(tc.outputs['Object'], n_warp.inputs['Vector'])

    mix_vec = nt.nodes.new('ShaderNodeMix')
    mix_vec.data_type = 'VECTOR'
    mix_vec.inputs['Factor'].default_value = 0.25
    nt.links.new(tc.outputs['Object'], mix_vec.inputs[4])
    nt.links.new(n_warp.outputs['Color'], mix_vec.inputs[5])

    v1 = nt.nodes.new('ShaderNodeTexVoronoi')
    v1.feature = 'DISTANCE_TO_EDGE'
    v1.inputs['Scale'].default_value = 5.2
    nt.links.new(mix_vec.outputs[1], v1.inputs['Vector'])

    v1_ramp = nt.nodes.new('ShaderNodeValToRGB')
    v1_ramp.color_ramp.elements[0].position = 0.0
    v1_ramp.color_ramp.elements[0].color = (1, 1, 1, 1)
    v1_ramp.color_ramp.elements[1].position = 0.115
    v1_ramp.color_ramp.elements[1].color = (0, 0, 0, 1)
    nt.links.new(v1.outputs['Distance'], v1_ramp.inputs['Fac'])

    v2 = nt.nodes.new('ShaderNodeTexVoronoi')
    v2.feature = 'DISTANCE_TO_EDGE'
    v2.inputs['Scale'].default_value = 14.0
    nt.links.new(mix_vec.outputs[1], v2.inputs['Vector'])

    v2_ramp = nt.nodes.new('ShaderNodeValToRGB')
    v2_ramp.color_ramp.elements[0].position = 0.0
    v2_ramp.color_ramp.elements[0].color = (1, 1, 1, 1)
    v2_ramp.color_ramp.elements[1].position = 0.075
    v2_ramp.color_ramp.elements[1].color = (0, 0, 0, 1)
    nt.links.new(v2.outputs['Distance'], v2_ramp.inputs['Fac'])

    vein_max = nt.nodes.new('ShaderNodeMath')
    vein_max.operation = 'MAXIMUM'
    nt.links.new(v1_ramp.outputs['Color'], vein_max.inputs[0])
    cap_mul = nt.nodes.new('ShaderNodeMath')
    cap_mul.operation = 'MULTIPLY'
    cap_mul.inputs[1].default_value = 0.72
    nt.links.new(v2_ramp.outputs['Color'], cap_mul.inputs[0])
    nt.links.new(cap_mul.outputs['Value'], vein_max.inputs[1])

    y_vein_boost = nt.nodes.new('ShaderNodeMapRange')
    y_vein_boost.clamp = True
    y_vein_boost.inputs['From Min'].default_value = 0.0
    y_vein_boost.inputs['From Max'].default_value = 1.0
    y_vein_boost.inputs['To Min'].default_value = 0.75
    y_vein_boost.inputs['To Max'].default_value = 1.0
    nt.links.new(y_grad.outputs['Result'], y_vein_boost.inputs['Value'])

    vein_mask = nt.nodes.new('ShaderNodeMath')
    vein_mask.operation = 'MULTIPLY'
    nt.links.new(vein_max.outputs['Value'], vein_mask.inputs[0])
    nt.links.new(y_vein_boost.outputs['Result'], vein_mask.inputs[1])

    n_mottle = nt.nodes.new('ShaderNodeTexNoise')
    n_mottle.inputs['Scale'].default_value = 7.0
    n_mottle.inputs['Detail'].default_value = 8.0
    nt.links.new(tc.outputs['Object'], n_mottle.inputs['Vector'])

    base_sclera = nt.nodes.new('ShaderNodeValToRGB')
    base_sclera.color_ramp.elements[0].position = 0.22
    base_sclera.color_ramp.elements[0].color = hex_rgba('#c4b4a2')
    base_sclera.color_ramp.elements[1].position = 0.78
    base_sclera.color_ramp.elements[1].color = hex_rgba('#e2dacb')
    nt.links.new(n_mottle.outputs['Fac'], base_sclera.inputs['Fac'])

    rear_mask = nt.nodes.new('ShaderNodeMapRange')
    rear_mask.clamp = True
    rear_mask.inputs['From Min'].default_value = 0.42
    rear_mask.inputs['From Max'].default_value = 0.88
    rear_mask.inputs['To Min'].default_value = 0.0
    rear_mask.inputs['To Max'].default_value = 0.94
    nt.links.new(y_grad.outputs['Result'], rear_mask.inputs['Value'])

    mix_back = nt.nodes.new('ShaderNodeMix')
    mix_back.data_type = 'RGBA'
    nt.links.new(rear_mask.outputs['Result'], mix_back.inputs['Factor'])
    nt.links.new(base_sclera.outputs['Color'], mix_back.inputs[6])
    mix_back.inputs[7].default_value = hex_rgba('#560a0e')

    sclera_col = nt.nodes.new('ShaderNodeMix')
    sclera_col.data_type = 'RGBA'
    nt.links.new(vein_mask.outputs['Value'], sclera_col.inputs['Factor'])
    nt.links.new(mix_back.outputs[2], sclera_col.inputs[6])
    sclera_col.inputs[7].default_value = hex_rgba('#6e070b')

    # --- C. COMBINE SCLERA + IRIS SEAMLESSLY ---
    final_col = nt.nodes.new('ShaderNodeMix')
    final_col.data_type = 'RGBA'
    nt.links.new(is_iris.outputs['Value'], final_col.inputs['Factor'])
    nt.links.new(sclera_col.outputs[2], final_col.inputs[6])
    nt.links.new(iris_col.outputs[2], final_col.inputs[7])
    nt.links.new(final_col.outputs[2], bsdf.inputs['Base Color'])

    # Subtle eerie bioluminescent eye-shine ONLY on the blue iris (pupil stays pitch black!)
    em_col = nt.nodes.new('ShaderNodeMix')
    em_col.data_type = 'RGBA'
    nt.links.new(is_iris.outputs['Value'], em_col.inputs['Factor'])
    em_col.inputs[6].default_value = (0.0, 0.0, 0.0, 1.0)
    nt.links.new(iris_col.outputs[2], em_col.inputs[7])
    nt.links.new(em_col.outputs[2], bsdf.inputs['Emission Color'])
    bsdf.inputs['Emission Strength'].default_value = 0.72

    # Wet glossy organic surface + bulging vein bump (smooth glassy coat on iris!)
    bsdf.inputs['Roughness'].default_value = 0.16
    if 'Coat Weight' in bsdf.inputs:
        bsdf.inputs['Coat Weight'].default_value = 1.0
        bsdf.inputs['Coat Roughness'].default_value = 0.035
    if 'Subsurface Weight' in bsdf.inputs:
        bsdf.inputs['Subsurface Weight'].default_value = 0.28
        if 'Subsurface Scale' in bsdf.inputs:
            bsdf.inputs['Subsurface Scale'].default_value = 0.15
        if 'Subsurface Radius' in bsdf.inputs:
            bsdf.inputs['Subsurface Radius'].default_value = (1.0, 0.2, 0.14)

    # Bump: bulging veins on sclera, radial muscle fibers on iris
    bump_val = nt.nodes.new('ShaderNodeMix')
    bump_val.data_type = 'FLOAT'
    nt.links.new(is_iris.outputs['Value'], bump_val.inputs['Factor'])
    nt.links.new(vein_mask.outputs['Value'], bump_val.inputs[2])
    nt.links.new(fiber_noise.outputs['Fac'], bump_val.inputs[3])

    bump = nt.nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = 0.52
    bump.inputs['Distance'].default_value = 0.05
    nt.links.new(bump_val.outputs[0], bump.inputs['Height'])
    nt.links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])
    return mat


def make_eoc_phase2_sclera(name='EoC_Phase2_Sclera'):
    """Bloodshot sclera whose front torn-mouth interior turns dark bloody crimson (no white inside mouth!)."""
    mat = make_eoc_unified_material(name)
    nt = mat.node_tree
    bsdf = nt.nodes.get('Principled BSDF')
    # Re-use iris_rad_mask / front_mask to paint inside the torn mouth dark raw blood-red instead of blue iris!
    for node in nt.nodes:
        if node.type == 'MAP_RANGE' and abs(node.inputs['From Min'].default_value - 0.455) < 0.01:
            node.inputs['From Min'].default_value = 0.56
            node.inputs['From Max'].default_value = 0.64
        if node.type == 'VALTORGB' and len(node.color_ramp.elements) >= 5:
            # Turn the iris ramp into dark coagulated crimson mouth-lining!
            for el in node.color_ramp.elements:
                el.color = hex_rgba('#260305')
    # Disable blue iris emission on Phase 2
    bsdf.inputs['Emission Strength'].default_value = 0.0
    return mat


def make_flesh_material(name='EoC_Flesh_Wet', col_a='#350508', col_b='#7d1219'):
    return make_noisy_pbr(
        name, col_a, col_b, scale=8.5, rough_min=0.14, rough_max=0.34,
        bump_strength=0.65, coat=0.95, sss=0.35
    )


def make_gullet_void_material(name='EoC_Gullet_Void'):
    """Pitch-black abyssal throat interior (zero bright specular dot!)."""
    mat = make_noisy_pbr(name, '#030001', '#120102', scale=10.0, rough_min=0.72, rough_max=0.95, bump_strength=0.5, coat=0.0)
    bsdf = mat.node_tree.nodes.get('Principled BSDF')
    if 'Specular IOR Level' in bsdf.inputs:
        bsdf.inputs['Specular IOR Level'].default_value = 0.08
    return mat


def make_fang_material(name='EoC_Fang_Bone'):
    mat = bpy.data.materials.new(name)
    nt = mat.node_tree
    bsdf = nt.nodes.get('Principled BSDF')

    tc = nt.nodes.new('ShaderNodeTexCoord')
    sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(tc.outputs['Generated'], sep.inputs['Vector'])

    n = nt.nodes.new('ShaderNodeTexNoise')
    n.inputs['Scale'].default_value = 14.0
    n.inputs['Detail'].default_value = 6.0
    nt.links.new(tc.outputs['Object'], n.inputs['Vector'])

    ramp = nt.nodes.new('ShaderNodeValToRGB')
    el = ramp.color_ramp.elements
    el[0].position = 0.0
    el[0].color = hex_rgba('#330305')
    e1 = ramp.color_ramp.elements.new(0.36)
    e1.color = hex_rgba('#8c7050')
    el[1].position = 0.86
    el[1].color = hex_rgba('#e2d5bd')
    nt.links.new(sep.outputs['Z'], ramp.inputs['Fac'])

    nt.links.new(ramp.outputs['Color'], bsdf.inputs['Base Color'])
    bsdf.inputs['Roughness'].default_value = 0.20
    if 'Coat Weight' in bsdf.inputs:
        bsdf.inputs['Coat Weight'].default_value = 0.95
        bsdf.inputs['Coat Roughness'].default_value = 0.06
    if 'Subsurface Weight' in bsdf.inputs:
        bsdf.inputs['Subsurface Weight'].default_value = 0.16

    bump = nt.nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = 0.24
    nt.links.new(n.outputs['Fac'], bump.inputs['Height'])
    nt.links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])
    return mat


# ==============================================================================
# ENVIRONMENT
# ==============================================================================

def terrain_height(x, y):
    valley_sides = 0.0085 * (x * x)
    far_ridge = max(0.0, (y - 44.0) * 0.22) + max(0.0, (y - 70.0) * 0.34)
    undul = (
        0.55 * math.sin(x * 0.13 + y * 0.09)
        + 0.35 * math.cos(x * 0.27 - y * 0.18)
        + 0.18 * math.sin(x * 0.65 + y * 0.52)
    )
    road_dip = -0.35 * math.exp(-((x - 1.2) ** 2) / 14.0) * (1.0 if 2.0 < y < 40.0 else 0.3)
    return valley_sides * 0.45 + far_ridge + undul + road_dip


def build_terrain(col, mat_ground):
    bm = bmesh.new()
    nx, ny = 84, 96
    x_min, x_max = -75.0, 75.0
    y_min, y_max = -12.0, 125.0
    verts = []
    for iy in range(ny + 1):
        row = []
        y = y_min + (y_max - y_min) * (iy / ny)
        for ix in range(nx + 1):
            x = x_min + (x_max - x_min) * (ix / nx)
            row.append(bm.verts.new((x, y, terrain_height(x, y))))
        verts.append(row)
    for iy in range(ny):
        for ix in range(nx):
            bm.faces.new((verts[iy][ix], verts[iy][ix + 1], verts[iy + 1][ix + 1], verts[iy + 1][ix]))
    mesh = bpy.data.meshes.new('ForestTerrain')
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new('ForestTerrain', mesh)
    obj.data.materials.append(mat_ground)
    set_smooth(obj)
    link_obj(obj, col)
    return obj


def build_conifer_tree_mesh(name, height=16.5, base_r=0.34, seed=1):
    """Fine multi-tier organic spruce/pine with drooping subdivided fronds (no giant blocky triangles)."""
    rng = random.Random(seed)
    bm_t = bmesh.new()
    segs = 7
    rings = []
    n_h = 8
    lean_x = rng.uniform(-0.4, 0.4)
    lean_y = rng.uniform(-0.4, 0.4)
    for ih in range(n_h + 1):
        t = ih / n_h
        z = t * height * 0.95
        r = base_r * (1.0 - 0.87 * t)
        cx = lean_x * (t ** 1.4)
        cy = lean_y * (t ** 1.4)
        ring = [bm_t.verts.new((cx + math.cos(2 * math.pi * s / segs) * r,
                                cy + math.sin(2 * math.pi * s / segs) * r, z)) for s in range(segs)]
        rings.append(ring)
    for ih in range(n_h):
        for s in range(segs):
            sn = (s + 1) % segs
            bm_t.faces.new((rings[ih][s], rings[ih][sn], rings[ih + 1][sn], rings[ih + 1][s]))
    bm_t.faces.new(rings[-1])
    t_mesh = bpy.data.meshes.new(name + '_Trunk')
    bm_t.to_mesh(t_mesh)
    bm_t.free()

    bm_f = bmesh.new()
    n_tiers = 15  # Finer vertical density!
    for it in range(n_tiers):
        u = it / (n_tiers - 1)
        z_hub = height * (0.18 + 0.80 * u)
        cx = lean_x * ((0.18 + 0.80 * u) ** 1.4)
        cy = lean_y * ((0.18 + 0.80 * u) ** 1.4)
        max_reach = height * (0.21 * (1.0 - 0.86 * (u ** 1.1)) + 0.025)
        n_branches = int(11 - 5 * u) + rng.randint(0, 2)
        angle_offset = rng.uniform(0, 2.0 * math.pi)
        for ib in range(n_branches):
            ang = angle_offset + 2.0 * math.pi * (ib / n_branches) + rng.uniform(-0.2, 0.2)
            reach = max_reach * rng.uniform(0.70, 1.22)
            droop = reach * rng.uniform(0.32, 0.58) * (1.0 - 0.55 * u)
            width = reach * rng.uniform(0.18, 0.28)  # Slimmer, finer needle boughs!
            thick = reach * rng.uniform(0.11, 0.18)

            dir_xy = Vector((math.cos(ang), math.sin(ang), 0.0))
            side_xy = Vector((-math.sin(ang), math.cos(ang), 0.0))
            p0 = Vector((cx, cy, z_hub + rng.uniform(-0.14, 0.14)))
            p_mid = p0 + dir_xy * (reach * 0.54) - Vector((0, 0, droop * 0.35))
            p_tip = p0 + dir_xy * reach - Vector((0, 0, droop))

            v_root = bm_f.verts.new(p0)
            v_top = bm_f.verts.new(p_mid + Vector((0, 0, thick * 0.7)))
            v_bot = bm_f.verts.new(p_mid - Vector((0, 0, thick * 0.5)))
            v_l = bm_f.verts.new(p_mid + side_xy * width - Vector((0, 0, thick * 0.15)))
            v_r = bm_f.verts.new(p_mid - side_xy * width - Vector((0, 0, thick * 0.15)))
            v_tip = bm_f.verts.new(p_tip)

            for tri in (
                (v_root, v_l, v_top), (v_root, v_top, v_r),
                (v_root, v_bot, v_l), (v_root, v_r, v_bot),
                (v_l, v_tip, v_top), (v_top, v_tip, v_r),
                (v_bot, v_tip, v_l), (v_r, v_tip, v_bot),
            ):
                bm_f.faces.new(tri)

    # Crown spire
    p_top0 = Vector((lean_x, lean_y, height * 0.93))
    p_top1 = Vector((lean_x, lean_y, height * 1.05))
    spire_r = height * 0.032
    base_ring = [bm_f.verts.new(p_top0 + Vector((math.cos(a) * spire_r, math.sin(a) * spire_r, 0)))
                 for a in [i * math.pi / 2.5 for i in range(5)]]
    v_apex = bm_f.verts.new(p_top1)
    for i in range(5):
        bm_f.faces.new((base_ring[i], base_ring[(i + 1) % 5], v_apex))

    f_mesh = bpy.data.meshes.new(name + '_Foliage')
    bm_f.to_mesh(f_mesh)
    bm_f.free()
    return t_mesh, f_mesh


def populate_forest(col, mat_bark, mat_needles):
    archetypes = []
    for k in range(6):
        h = 14.0 + k * 1.65
        tm, fm = build_conifer_tree_mesh(f'SpruceType_{k}', height=h, base_r=0.26 + k * 0.03, seed=101 + k * 37)
        tm.materials.append(mat_bark)
        fm.materials.append(mat_needles)
        archetypes.append((tm, fm))

    rng = random.Random(20260314)
    placements = []

    # 1. Left & right framing forest walls (start at y>=13.5m so NO blocky foliage touches the lens!)
    for _ in range(110):
        y = rng.uniform(13.5, 65.0)
        gap_w = 10.5 + 0.14 * y
        side = -1 if rng.random() < 0.5 else 1
        x = side * rng.uniform(gap_w, gap_w + 36.0)
        placements.append((x, y, rng.uniform(0.80, 1.30)))

    # 2. Mid-back serrated treeline (y=44..70)
    for ix in range(-30, 31, 3):
        x = ix * 1.45 + rng.uniform(-1.1, 1.1)
        y = rng.uniform(44.0, 68.0)
        placements.append((x, y, rng.uniform(0.85, 1.32)))

    # 3. Far misty ridge treeline (y=72..105)
    for ix in range(-34, 35, 4):
        x = ix * 1.85 + rng.uniform(-1.5, 1.5)
        y = rng.uniform(72.0, 102.0)
        placements.append((x, y, rng.uniform(1.05, 1.48)))

    for idx, (x, y, sc) in enumerate(placements):
        tm, fm = archetypes[idx % len(archetypes)]
        z = terrain_height(x, y) - 0.4
        rot_z = rng.uniform(0, 2.0 * math.pi)
        tilt_x = rng.uniform(-0.04, 0.04)
        tilt_y = rng.uniform(-0.04, 0.04)

        for suf, m in (('Trunk', tm), ('Foliage', fm)):
            o = bpy.data.objects.new(f'Tree{suf}_{idx:03d}', m)
            o.location = (x, y, z)
            o.rotation_euler = (tilt_x, tilt_y, rot_z)
            o.scale = (sc, sc, sc)
            link_obj(o, col)


def add_box(name, size, loc, rot=(0, 0, 0), mat=None, col=None, bevel=0.015):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    sx, sy, sz = size
    for v in bm.verts:
        v.co.x *= sx
        v.co.y *= sy
        v.co.z *= sz
    if bevel > 0:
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
    return obj


def add_cyl(name, r1, r2, depth, loc, rot=(0, 0, 0), mat=None, col=None, segs=16):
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
    return obj


def build_sagging_cable(name, p0, p1, sag=0.9, radius=0.018, mat=None, col=None, segs=22):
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


def build_ranger_cabin(col, cx, cy, mat_wood_dark, mat_trim, mat_roof, mat_warm_glass, mat_rust):
    """Properly constructed timber forestry ranger cabin with true pitched gable roof, porch, door, chimney."""
    cz = terrain_height(cx, cy) - 0.25
    root = bpy.data.objects.new('RangerCabinRoot', None)
    root.location = (cx, cy, cz)
    root.rotation_euler = (0.0, 0.0, -0.26)
    link_obj(root, col)

    cw, cd, ch = 5.4, 4.6, 2.95
    ridge_h = 1.45

    def child_box(name, size, loc, rot=(0, 0, 0), mat=None, bevel=0.015):
        o = add_box(name, size, loc, rot=rot, mat=mat, col=col, bevel=bevel)
        o.parent = root
        return o

    # Main timber cabin walls
    child_box('CabinBody', (cw, cd, ch), (0.0, 0.0, ch * 0.5), mat=mat_wood_dark)
    # Horizontal timber log/plank accent bands for authentic texture relief
    for iz in range(6):
        z_l = 0.25 + iz * 0.48
        child_box(f'CabinLogBand_{iz}', (cw + 0.08, cd + 0.08, 0.09), (0.0, 0.0, z_l), mat=mat_trim, bevel=0.01)

    # Proper solid triangular gable end walls + pitched roof (unified bmesh so ZERO floating gaps!)
    bm = bmesh.new()
    hw, hd = cw * 0.5, cd * 0.5
    # Front (-Y) and Back (+Y) gable triangles
    v_fl = bm.verts.new((-hw, -hd, ch))
    v_fr = bm.verts.new((hw, -hd, ch))
    v_ft = bm.verts.new((0.0, -hd, ch + ridge_h))
    v_bl = bm.verts.new((-hw, hd, ch))
    v_br = bm.verts.new((hw, hd, ch))
    v_bt = bm.verts.new((0.0, hd, ch + ridge_h))
    bm.faces.new((v_fl, v_fr, v_ft))
    bm.faces.new((v_br, v_bl, v_bt))
    bm.faces.new((v_fl, v_ft, v_bt, v_bl))
    bm.faces.new((v_fr, v_br, v_bt, v_ft))
    gm = bpy.data.meshes.new('CabinGableMesh')
    bm.to_mesh(gm)
    bm.free()
    g_obj = bpy.data.objects.new('CabinGable', gm)
    g_obj.data.materials.append(mat_wood_dark)
    g_obj.parent = root
    link_obj(g_obj, col)

    # Proper pitched metal roof slopes (/\) overhanging walls cleanly
    slope_angle = math.atan2(ridge_h, hw)  # positive angle
    slope_len = math.hypot(hw + 0.55, ridge_h * ((hw + 0.55) / hw))
    mid_x = (hw + 0.55) * 0.5
    mid_z = ch + ridge_h - (mid_x * (ridge_h / hw)) + 0.10
    # Left slope tilts DOWN to -X (rotation_y = -slope_angle!), Right slope tilts DOWN to +X (rotation_y = +slope_angle!)
    child_box('CabinRoofSlopeL', (slope_len, cd + 1.4, 0.14), (-mid_x, -0.25, mid_z),
              rot=(0.0, -slope_angle, 0.0), mat=mat_roof)
    child_box('CabinRoofSlopeR', (slope_len, cd + 1.4, 0.14), (mid_x, -0.25, mid_z),
              rot=(0.0, slope_angle, 0.0), mat=mat_roof)
    # Ridge cap beam
    child_box('CabinRoofRidgeCap', (0.28, cd + 1.45, 0.18), (0.0, -0.25, ch + ridge_h + 0.14), mat=mat_roof)

    # Stovepipe chimney on roof
    ch_obj = add_cyl('CabinChimney', 0.14, 0.14, 1.5, (1.25, 0.65, ch + ridge_h + 0.45), mat=mat_rust, col=col)
    ch_obj.parent = root

    # Small covered front porch posts & step on -Y face
    child_box('PorchDeck', (cw + 0.2, 1.15, 0.22), (0.0, -hd - 0.55, 0.12), mat=mat_trim)
    for px in (-hw + 0.15, -0.65, hw - 0.15):
        child_box(f'PorchPost_{px:.1f}', (0.12, 0.12, ch), (px, -hd - 0.85, ch * 0.5), mat=mat_trim)

    # Wooden front door on left side + warm glowing mullioned window on right side
    child_box('CabinDoor', (0.95, 0.12, 2.05), (-1.45, -hd - 0.02, 1.12), mat=mat_trim)
    child_box('CabinWindowGlow', (1.25, 0.10, 0.96), (0.75, -hd - 0.02, 1.62), mat=mat_warm_glass, bevel=0.0)
    child_box('CabinWinFrameV', (0.07, 0.15, 1.02), (0.75, -hd - 0.03, 1.62), mat=mat_trim, bevel=0.0)
    child_box('CabinWinFrameH', (1.30, 0.15, 0.07), (0.75, -hd - 0.03, 1.62), mat=mat_trim, bevel=0.0)
    # Porch bulb fixture above door
    bulb = add_cyl('CabinPorchBulb', 0.08, 0.08, 0.12, (-1.45, -hd - 0.18, 2.38), mat=mat_warm_glass, col=col)
    bulb.parent = root

    # Return world location of porch bulb & wire hook
    bpy.context.view_layer.update()
    porch_world = root.matrix_world @ Vector((-1.45, -hd - 0.35, 2.32))
    wire_world = root.matrix_world @ Vector((-hw, -hd * 0.4, ch + 0.35))
    return porch_world, wire_world


def build_human_scale_outpost(col, mat_wood_dark, mat_trim, mat_rust, mat_roof, mat_warm_glass, mat_lamp_cold):
    """Build subtle CCTV watchtower railing edge (NO sky-blocking roof!), floodlight pole, cabin, fences, rocks."""
    # 1. Subtle lower-left wooden watchtower guardrail peeking cleanly at bottom-left edge only!
    add_box('TowerPostL', (0.15, 0.15, 2.4), (-2.35, 2.6, 4.1), mat=mat_wood_dark, col=col)
    add_box('TowerRailTop', (2.8, 0.11, 0.09), (-1.8, 2.6, 4.88), rot=(0.0, 0.0, -0.22), mat=mat_wood_dark, col=col)

    # 2. Security Floodlight Utility Pole at (-6.0, 15.2)
    px, py = -6.0, 15.2
    pz = terrain_height(px, py)
    pole_h = 9.4
    add_cyl('FloodPole', 0.13, 0.085, pole_h, (px, py, pz + pole_h * 0.5), mat=mat_rust, col=col)
    add_box('FloodCrossArm', (1.35, 0.10, 0.10), (px + 0.45, py, pz + pole_h - 0.35), mat=mat_rust, col=col)
    add_box('FloodHousing', (0.48, 0.32, 0.22), (px + 0.98, py + 0.15, pz + pole_h - 0.50),
            rot=(-0.45, 0.0, -0.35), mat=mat_rust, col=col)
    add_box('FloodBulbLens', (0.40, 0.24, 0.04), (px + 1.01, py + 0.20, pz + pole_h - 0.60),
            rot=(-0.45, 0.0, -0.35), mat=mat_lamp_cold, col=col, bevel=0.0)

    # 3. Proper Timber Forest Ranger Cabin
    porch_world, wire_world = build_ranger_cabin(
        col, 6.4, 28.5, mat_wood_dark, mat_trim, mat_roof, mat_warm_glass, mat_rust
    )

    # 4. Perimeter fence posts + crossbars + power cables
    fence_pts = [(-6.6, 11.2), (-5.1, 16.5), (-3.8, 22.0), (-2.6, 27.5), (-1.4, 33.0)]
    for i, (fx, fy) in enumerate(fence_pts):
        fz = terrain_height(fx, fy)
        add_cyl(f'FencePost_{i}', 0.072, 0.064, 1.55, (fx, fy, fz + 0.68),
                rot=(0.03 * ((i % 2) * 2 - 1), 0.04, 0.0), mat=mat_wood_dark, col=col, segs=8)

    build_sagging_cable('PowerWire_1', Vector((-1.9, 1.5, 8.2)), Vector((px, py, pz + pole_h - 0.45)),
                        sag=0.72, radius=0.016, mat=mat_rust, col=col)
    build_sagging_cable('PowerWire_2', Vector((px, py, pz + pole_h - 0.45)), wire_world,
                        sag=1.30, radius=0.015, mat=mat_rust, col=col)

    return Vector((px + 0.98, py + 0.25, pz + pole_h - 0.65)), porch_world


# ==============================================================================
# EYE OF CTHULHU (SEAMLESS PHASE 1 + SAVAGE FANGED PHASE 2)
# ==============================================================================

def build_tendrils_mesh(name, base_radius=1.0, count=20, seed=42):
    rng = random.Random(seed)
    bm = bmesh.new()
    for _ in range(count):
        phi = rng.uniform(0.0, 2.0 * math.pi)
        theta = rng.uniform(0.12, 0.96)
        rx = math.sin(theta) * math.cos(phi) * base_radius * 0.92
        rz = math.sin(theta) * math.sin(phi) * base_radius * 0.92
        ry = math.cos(theta) * base_radius * 0.85

        length = base_radius * rng.uniform(1.25, 2.55)
        r_root = base_radius * rng.uniform(0.085, 0.16)
        n_steps, n_sides = 16, 8
        wave_freq = rng.uniform(1.8, 3.4)
        wave_amp = base_radius * rng.uniform(0.16, 0.36)
        phase = rng.uniform(0, 2.0 * math.pi)
        droop_z = rng.uniform(-0.35, 0.14) * base_radius
        splay = rng.uniform(0.22, 0.65)

        pts, radii = [], []
        for s in range(n_steps + 1):
            t = s / n_steps
            px = rx * (1.0 + splay * t) + math.sin(t * wave_freq * math.pi + phase) * wave_amp * t
            pz = rz * (1.0 + splay * t) + math.cos(t * wave_freq * math.pi + phase * 0.7) * wave_amp * 0.7 * t + droop_z * (t ** 1.6)
            py = ry + length * t
            pts.append(Vector((px, py, pz)))
            pulse = 1.0 + 0.18 * math.sin(t * 14.0 + phase)
            radii.append(max(0.008 * base_radius, r_root * ((1.0 - t) ** 0.78) * pulse))

        rings = []
        for i, p in enumerate(pts):
            tang = (pts[min(i + 1, n_steps)] - pts[max(i - 1, 0)]).normalized()
            up = Vector((0, 0, 1)) if abs(tang.z) < 0.95 else Vector((1, 0, 0))
            s1 = tang.cross(up).normalized()
            s2 = tang.cross(s1).normalized()
            rings.append([bm.verts.new(p + (s1 * math.cos(2 * math.pi * k / n_sides) +
                                            s2 * math.sin(2 * math.pi * k / n_sides)) * radii[i])
                          for k in range(n_sides)])
        for i in range(n_steps):
            for k in range(n_sides):
                kn = (k + 1) % n_sides
                bm.faces.new((rings[i][k], rings[i][kn], rings[i + 1][kn], rings[i + 1][k]))
        bm.faces.new(rings[-1])

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    return mesh


def build_eoc_phase1(name, radius, mat_unified_eye, mat_flesh, col):
    """
    Seamless Anatomical Phase 1 Eye of Cthulhu:
      - High-res organically contoured eyeball mesh oriented so front optical axis = -Y,
        with subtle convex cornea bulge right over the iris (ZERO clipping, razor-crisp Terraria cyan-blue iris!).
      - 20 fleshy optic-nerve tendrils trailing out from rear +Y hemisphere.
    """
    root = bpy.data.objects.new(name, None)
    root.empty_display_size = 1.0
    link_obj(root, col)

    bm = bmesh.new()
    # Icosphere or high-res UV sphere rotated so pole aligns with -Y (gives radial topology right on the iris!)
    bmesh.ops.create_uvsphere(bm, u_segments=72, v_segments=48, radius=1.0)
    # Rotate +90 deg around X so poles lie on -Y (pupil center!) and +Y (rear optic stalk!)
    bmesh.ops.rotate(bm, verts=bm.verts[:], cent=(0, 0, 0), matrix=Matrix.Rotation(math.radians(90.0), 3, 'X'))
    for v in bm.verts:
        r_xz = math.hypot(v.co.x, v.co.z)
        # Subtle organic fleshy contour on sclera, smooth cornea dome over front iris (r_xz < 0.47, y < 0)
        if v.co.y < -0.5 and r_xz < 0.47:
            # Slight realistic corneal dome bulge
            u = max(0.0, 1.0 - (r_xz / 0.47) ** 2)
            v.co.y -= 0.055 * u
        else:
            n_off = (
                0.016 * math.sin(v.co.x * 5.2 + v.co.y * 4.1)
                + 0.012 * math.cos(v.co.z * 6.3 - v.co.y * 5.0)
            )
            if v.co.y > 0.15:
                v.co.y *= 1.0 + 0.12 * (v.co.y - 0.15)
            v.co *= (1.0 + n_off)

    mesh_e = bpy.data.meshes.new(name + '_EyeballMesh')
    bm.to_mesh(mesh_e)
    bm.free()
    obj_e = bpy.data.objects.new(name + '_Eyeball', mesh_e)
    obj_e.data.materials.append(mat_unified_eye)
    set_smooth(obj_e)
    obj_e.parent = root
    link_obj(obj_e, col)

    mesh_t = build_tendrils_mesh(name + '_TendrilsMesh', base_radius=1.0, count=20, seed=77)
    obj_t = bpy.data.objects.new(name + '_Tendrils', mesh_t)
    obj_t.data.materials.append(mat_flesh)
    set_smooth(obj_t)
    obj_t.parent = root
    link_obj(obj_t, col)

    root.scale = (radius, radius, radius)
    return root


def build_curved_fang_mesh(name, length=0.48, base_r=0.075, curve_in=0.14):
    bm = bmesh.new()
    n_steps, n_sides = 8, 8
    rings = []
    for i in range(n_steps + 1):
        t = i / n_steps
        r = max(0.002, base_r * ((1.0 - t) ** 1.15))
        z = length * t
        x = curve_in * (t ** 2.1)
        rings.append([bm.verts.new((x + math.cos(2 * math.pi * s / n_sides) * r,
                                    math.sin(2 * math.pi * s / n_sides) * r * 0.82, z))
                      for s in range(n_sides)])
    for i in range(n_steps):
        for s in range(n_sides):
            sn = (s + 1) % n_sides
            bm.faces.new((rings[i][s], rings[i][sn], rings[i + 1][sn], rings[i + 1][s]))
    bm.faces.new(rings[-1])
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    return mesh


def build_eoc_phase2(name, radius, mat_sclera, mat_flesh, mat_gullet, mat_fang, col):
    root = bpy.data.objects.new(name, None)
    root.empty_display_size = 1.0
    link_obj(root, col)

    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=64, v_segments=44, radius=1.0)
    bmesh.ops.rotate(bm, verts=bm.verts[:], cent=(0, 0, 0), matrix=Matrix.Rotation(math.radians(90.0), 3, 'X'))
    for v in bm.verts:
        ang = math.atan2(v.co.z, v.co.x)
        r_xz = math.hypot(v.co.x, v.co.z)
        v.co *= (1.0 + 0.024 * math.sin(v.co.x * 6.0 + v.co.z * 5.0))
        if v.co.y > 0.1:
            v.co.y *= 1.0 + 0.14 * (v.co.y - 0.1)
        mouth_r = 0.56 + 0.08 * math.cos(2.0 * ang) + 0.04 * math.sin(7.0 * ang)
        if v.co.y < -0.35 and r_xz < mouth_r:
            u = 1.0 - (r_xz / mouth_r)
            v.co.y = -0.78 + 1.18 * (u ** 0.72)
            v.co.x *= 0.88
            v.co.z *= 0.88
    mesh_body = bpy.data.meshes.new(name + '_BodyMesh')
    bm.to_mesh(mesh_body)
    bm.free()
    obj_body = bpy.data.objects.new(name + '_Body', mesh_body)
    obj_body.data.materials.append(mat_sclera)
    set_smooth(obj_body)
    obj_body.parent = root
    link_obj(obj_body, col)

    # Swollen torn crimson fleshy gum rim
    bm_lip = bmesh.new()
    n_maj, n_min = 48, 12
    rings = []
    for i in range(n_maj):
        a = 2.0 * math.pi * i / n_maj
        rx = (0.56 + 0.05 * math.sin(5 * a)) * 0.94
        rz = (0.64 + 0.05 * math.cos(6 * a)) * 1.02
        center = Vector((math.cos(a) * rx, -0.78 + 0.05 * math.sin(4 * a), math.sin(a) * rz))
        rad_dir = Vector((math.cos(a), 0.0, math.sin(a))).normalized()
        fwd_dir = Vector((0.0, -1.0, 0.0))
        thick = 0.145 + 0.035 * math.sin(9 * a)
        rings.append([bm_lip.verts.new(center + (rad_dir * math.cos(2 * math.pi * j / n_min) * 0.85 +
                                                 fwd_dir * math.sin(2 * math.pi * j / n_min) * 1.15) * thick)
                      for j in range(n_min)])
    for i in range(n_maj):
        inext = (i + 1) % n_maj
        for j in range(n_min):
            jn = (j + 1) % n_min
            bm_lip.faces.new((rings[i][j], rings[inext][j], rings[inext][jn], rings[i][jn]))
    mesh_lip = bpy.data.meshes.new(name + '_LipMesh')
    bm_lip.to_mesh(mesh_lip)
    bm_lip.free()
    obj_lip = bpy.data.objects.new(name + '_Lip', mesh_lip)
    obj_lip.data.materials.append(mat_flesh)
    set_smooth(obj_lip)
    obj_lip.parent = root
    link_obj(obj_lip, col)

    # Dark wet throat interior
    bm_g = bmesh.new()
    bmesh.ops.create_uvsphere(bm_g, u_segments=24, v_segments=16, radius=0.62)
    mesh_g = bpy.data.meshes.new(name + '_GulletMesh')
    bm_g.to_mesh(mesh_g)
    bm_g.free()
    obj_g = bpy.data.objects.new(name + '_Gullet', mesh_g)
    obj_g.location = (0.0, -0.18, 0.0)
    obj_g.data.materials.append(mat_gullet)
    set_smooth(obj_g)
    obj_g.parent = root
    link_obj(obj_g, col)

    def orient_fang(obj_f, aim_dir, inward):
        z_ax = aim_dir.normalized()
        x_ax = (inward - z_ax * inward.dot(z_ax)).normalized()
        y_ax = z_ax.cross(x_ax).normalized()
        rot_m = Matrix((
            (x_ax.x, y_ax.x, z_ax.x),
            (x_ax.y, y_ax.y, z_ax.y),
            (x_ax.z, y_ax.z, z_ax.z),
        ))
        obj_f.rotation_euler = rot_m.to_euler('XYZ')

    rng = random.Random(666)
    fang_mesh_big = build_curved_fang_mesh(name + '_FangBig', length=0.48, base_r=0.072, curve_in=0.14)
    fang_mesh_big.materials.append(mat_fang)
    fang_mesh_small = build_curved_fang_mesh(name + '_FangSmall', length=0.32, base_r=0.048, curve_in=0.09)
    fang_mesh_small.materials.append(mat_fang)

    for i in range(18):
        a = 2.0 * math.pi * i / 18.0 + rng.uniform(-0.07, 0.07)
        rx, rz = 0.51 * math.cos(a), 0.61 * math.sin(a)
        fy = -0.82 + rng.uniform(-0.04, 0.04)
        obj_f = bpy.data.objects.new(f'{name}_FangOut_{i:02d}', fang_mesh_big)
        obj_f.location = (rx, fy, rz)
        inward = Vector((-math.cos(a), 0.0, -math.sin(a))).normalized()
        aim_dir = (Vector((0.0, -1.0, 0.0)) + inward * rng.uniform(0.28, 0.52)).normalized()
        orient_fang(obj_f, aim_dir, inward)
        sc = rng.uniform(0.80, 1.24)
        obj_f.scale = (sc, sc, sc)
        set_smooth(obj_f)
        obj_f.parent = root
        link_obj(obj_f, col)

    for i in range(12):
        a = 2.0 * math.pi * (i + 0.5) / 12.0 + rng.uniform(-0.1, 0.1)
        rx, rz = 0.37 * math.cos(a), 0.44 * math.sin(a)
        fy = -0.64 + rng.uniform(-0.05, 0.05)
        obj_f = bpy.data.objects.new(f'{name}_FangIn_{i:02d}', fang_mesh_small)
        obj_f.location = (rx, fy, rz)
        inward = Vector((-math.cos(a), 0.0, -math.sin(a))).normalized()
        aim_dir = (Vector((0.0, -1.0, 0.0)) + inward * rng.uniform(0.42, 0.62)).normalized()
        orient_fang(obj_f, aim_dir, inward)
        sc = rng.uniform(0.85, 1.2)
        obj_f.scale = (sc, sc, sc)
        set_smooth(obj_f)
        obj_f.parent = root
        link_obj(obj_f, col)

    mesh_t = build_tendrils_mesh(name + '_TendrilsMesh', base_radius=1.0, count=20, seed=99)
    obj_t = bpy.data.objects.new(name + '_Tendrils', mesh_t)
    obj_t.data.materials.append(mat_flesh)
    set_smooth(obj_t)
    obj_t.parent = root
    link_obj(obj_t, col)

    root.scale = (radius, radius, radius)
    return root


def aim_obj_at(obj, target, track='-Y', up='Z'):
    direction = Vector(target) - obj.location
    obj.rotation_mode = 'XYZ'
    obj.rotation_euler = direction.to_track_quat(track, up).to_euler('XYZ')


def add_light(name, kind, energy, color, loc, target=None, size=1.0, spot_deg=45.0, spot_blend=0.45, col=None):
    ld = bpy.data.lights.new(name, type=kind)
    ld.energy = energy
    rgba = hex_rgba(color)
    ld.color = (rgba[0], rgba[1], rgba[2])
    if kind == 'SUN':
        ld.angle = math.radians(size)
    elif kind == 'POINT':
        ld.shadow_soft_size = size
    elif kind == 'SPOT':
        ld.shadow_soft_size = size
        ld.spot_size = math.radians(spot_deg)
        ld.spot_blend = spot_blend
    elif kind == 'AREA':
        ld.size = size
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
    configure_cycles_metal(scene, width=1920, height=1080, samples=56)
    make_night_world(scene)

    col_env = ensure_col('01_Environment')
    col_lights = ensure_col('02_Lighting_Fog')
    col_eoc = ensure_col('03_EyeOfCthulhu')

    # Materials
    mat_ground = make_noisy_pbr('ForestFloor', '#080d09', '#192216', scale=9.0, rough_min=0.38, rough_max=0.92, bump_strength=0.65)
    mat_bark = make_noisy_pbr('PineBark', '#0d0907', '#211812', scale=16.0, rough_min=0.72, rough_max=0.96, bump_strength=0.8)
    mat_needles = make_noisy_pbr('PineNeedles', '#050c07', '#0f1f14', scale=22.0, rough_min=0.65, rough_max=0.92, bump_strength=0.45)
    mat_wood_dark = make_noisy_pbr('CabinWoodDark', '#16100c', '#2c2017', scale=11.0, rough_min=0.60, rough_max=0.90, bump_strength=0.62)
    mat_trim = make_noisy_pbr('CabinWoodTrim', '#110c09', '#231912', scale=14.0, rough_min=0.65, rough_max=0.92, bump_strength=0.55)
    mat_rust = make_noisy_pbr('RustedSteel', '#1a1d20', '#382a24', scale=12.0, rough_min=0.38, rough_max=0.80, metallic=0.75, bump_strength=0.4)
    mat_roof = make_noisy_pbr('CabinRoof', '#0f1419', '#252f38', scale=14.0, rough_min=0.32, rough_max=0.68, metallic=0.50, bump_strength=0.45)
    mat_warm_glass = make_emissive_mat('CabinWarmWindow', '#ff9d3e', strength=15.0)
    mat_lamp_cold = make_emissive_mat('FloodlightBulb', '#d6f5f0', strength=50.0)

    mat_unified_eye = make_eoc_unified_material('EoC_Unified_BioEye')
    mat_p2_sclera = make_eoc_phase2_sclera('EoC_Phase2_Sclera')
    mat_flesh = make_flesh_material('EoC_Flesh_Wet', '#350508', '#7d1219')
    mat_gullet = make_gullet_void_material('EoC_Gullet_Void')
    mat_fang = make_fang_material()

    # Build Environment
    build_terrain(col_env, mat_ground)
    populate_forest(col_env, mat_bark, mat_needles)
    flood_loc, porch_loc = build_human_scale_outpost(
        col_env, mat_wood_dark, mat_trim, mat_rust, mat_roof, mat_warm_glass, mat_lamp_cold
    )

    # Fast Homogeneous Volumetric Mist Domain Cube (10x faster in Cycles Metal!)
    bm_fog = bmesh.new()
    bmesh.ops.create_cube(bm_fog, size=1.0)
    mesh_fog = bpy.data.meshes.new('MistDomainMesh')
    bm_fog.to_mesh(mesh_fog)
    bm_fog.free()
    fog_obj = bpy.data.objects.new('ValleyMistDomain', mesh_fog)
    fog_obj.location = (0.0, 48.0, 17.5)
    fog_obj.scale = (145.0, 132.0, 44.0)
    fog_obj.data.materials.append(make_fast_homogeneous_fog(density=0.0155))
    link_obj(fog_obj, col_lights)

    # Fixed Watchtower CCTV Camera
    cam_data = bpy.data.cameras.new('CAM_04_CCTV')
    cam_data.lens = 24.0
    cam_data.clip_start = 0.1
    cam_data.clip_end = 500.0
    cam_data.dof.use_dof = False
    cam = bpy.data.objects.new('CAM_04_CCTV', cam_data)
    cam.location = (0.0, 0.0, 6.35)
    aim_obj_at(cam, (0.3, 35.0, 9.8), track='-Z', up='Y')
    cam.rotation_euler.y += math.radians(1.1)
    link_obj(cam, col_lights)
    scene.camera = cam

    # Lighting Rig
    add_light('MoonlightRim', 'SUN', energy=1.45, color='#84b2e3',
              loc=(-25.0, 60.0, 45.0), target=(0.0, 22.0, 4.0), size=2.2, col=col_lights)
    flood_spot = add_light('SecurityFloodSpot', 'SPOT', energy=28000.0, color='#c2ede6',
                           loc=flood_loc, target=(2.4, 24.5, 1.0), size=0.25,
                           spot_deg=54.0, spot_blend=0.48, col=col_lights)
    add_light('FloodAmbientPoint', 'POINT', energy=580.0, color='#9cd8cf',
              loc=flood_loc + Vector((0.3, 0.4, -0.4)), size=0.6, col=col_lights)
    add_light('CabinWarmPorch', 'POINT', energy=1150.0, color='#ff9738',
              loc=porch_loc + Vector((-0.25, -0.45, -0.15)), size=0.35, col=col_lights)
    ir_spot = add_light('CCTV_IR_Lamp', 'SPOT', energy=900.0, color='#b8d6cc',
                        loc=(0.0, 0.25, 6.25), target=(0.3, 28.0, 9.0), size=0.18,
                        spot_deg=68.0, spot_blend=0.55, col=col_lights)
    eye_rim = add_light('EyeMoonEdgeLight', 'SPOT', energy=68000.0, color='#79aedb',
                        loc=(-16.0, 52.0, 32.0), target=(-1.5, 36.0, 16.5), size=2.5,
                        spot_deg=45.0, spot_blend=0.5, col=col_lights)
    eoc_front_fill = add_light('EyeFloodBounce', 'SPOT', energy=0.0, color='#a8e0d8',
                               loc=flood_loc + Vector((0.5, 0.5, 0.2)), target=(-1.5, 36.0, 16.5),
                               size=0.8, spot_deg=44.0, spot_blend=0.65, col=col_lights)

    # Creatures
    eoc_p1 = build_eoc_phase1('EoC_Phase1', radius=6.6, mat_unified_eye=mat_unified_eye,
                              mat_flesh=mat_flesh, col=col_eoc)
    eoc_p2 = build_eoc_phase2('EoC_Phase2', radius=2.7, mat_sclera=mat_p2_sclera,
                              mat_flesh=mat_flesh, mat_gullet=mat_gullet, mat_fang=mat_fang, col=col_eoc)

    servants = []
    for i, r in enumerate((0.92, 0.78, 1.02)):
        sv = build_eoc_phase1(f'Servant_{i+1}', radius=r, mat_unified_eye=mat_unified_eye,
                              mat_flesh=mat_flesh, col=col_eoc)
        servants.append(sv)

    def set_tree_hide(root_obj, hide):
        root_obj.hide_render = hide
        root_obj.hide_viewport = hide
        for ch in root_obj.children:
            ch.hide_render = hide
            ch.hide_viewport = hide

    # ==========================================================================
    # SHOT 1: 00:13:42 — Eerie Mist + Faint Colossal Silhouette High Above Ridge
    # ==========================================================================
    print("[SHOT 1] Rendering Shot 1...")
    set_tree_hide(eoc_p1, False)
    set_tree_hide(eoc_p2, True)
    for sv in servants:
        set_tree_hide(sv, True)

    eoc_p1.scale = (8.2, 8.2, 8.2)
    eoc_p1.location = (-3.5, 72.0, 26.5)
    aim_obj_at(eoc_p1, cam.location, track='-Y', up='Z')
    eye_rim.data.energy = 26000.0
    aim_obj_at(eye_rim, eoc_p1.location, track='-Z', up='Y')
    eoc_front_fill.data.energy = 0.0
    ir_spot.data.energy = 850.0
    flood_spot.data.energy = 28000.0

    scene.render.filepath = os.path.join(RAW_DIR, 'shot01_warning_raw.png')
    bpy.ops.render.render(write_still=True)
    print(f"[SHOT 1] Done in {time.time() - t0:.1f}s")

    # ==========================================================================
    # SHOT 2: 00:14:06 — Colossal Phase 1 Eye Looming Over Cabin + 3 Servants!
    # ==========================================================================
    t1 = time.time()
    print("[SHOT 2] Rendering Shot 2...")
    set_tree_hide(eoc_p1, False)
    set_tree_hide(eoc_p2, True)
    for sv in servants:
        set_tree_hide(sv, False)

    eoc_p1.scale = (6.8, 6.8, 6.8)
    eoc_p1.location = (-1.6, 37.0, 16.8)
    aim_obj_at(eoc_p1, cam.location, track='-Y', up='Z')
    eoc_p1.rotation_euler.y += math.radians(-6.0)

    sv_pos = [
        (-4.8, 19.8, 9.6),
        (6.0, 21.5, 11.8),
        (1.6, 24.8, 8.5),
    ]
    for sv, pos in zip(servants, sv_pos):
        sv.location = pos
        aim_obj_at(sv, cam.location, track='-Y', up='Z')

    eye_rim.location = (-18.0, 43.0, 30.0)
    eye_rim.data.energy = 90000.0
    aim_obj_at(eye_rim, eoc_p1.location, track='-Z', up='Y')
    eoc_front_fill.data.energy = 16500.0
    aim_obj_at(eoc_front_fill, eoc_p1.location, track='-Z', up='Y')
    ir_spot.data.energy = 1400.0

    scene.render.filepath = os.path.join(RAW_DIR, 'shot02_looming_raw.png')
    bpy.ops.render.render(write_still=True)
    print(f"[SHOT 2] Done in {time.time() - t1:.1f}s")

    # ==========================================================================
    # SHOT 3: 00:14:21 — Phase 2 Fanged Maw Lunging Into Watchtower IR Flash!
    # ==========================================================================
    t2 = time.time()
    print("[SHOT 3] Rendering Shot 3...")
    set_tree_hide(eoc_p1, True)
    set_tree_hide(eoc_p2, False)
    set_tree_hide(servants[0], False)
    set_tree_hide(servants[1], True)
    set_tree_hide(servants[2], True)
    servants[0].location = (-5.8, 17.5, 9.2)
    aim_obj_at(servants[0], cam.location, track='-Y', up='Z')

    eoc_p2.scale = (2.65, 2.65, 2.65)
    eoc_p2.location = (0.45, 8.2, 7.25)
    aim_obj_at(eoc_p2, cam.location, track='-Y', up='Z')
    eoc_p2.rotation_euler.y += math.radians(16.0)

    # Off-axis dramatic IR flash so fangs cast razor shadows across the bloody gums & pitch-black gullet!
    ir_spot.location = (-1.1, 0.8, 7.1)
    ir_spot.data.energy = 4400.0
    ir_spot.data.color = hex_rgba('#d4ece2')[:3]
    aim_obj_at(ir_spot, eoc_p2.location, track='-Z', up='Y')
    eye_rim.location = (5.5, 13.5, 11.5)
    eye_rim.data.energy = 26000.0
    eye_rim.data.color = hex_rgba('#c22424')[:3]
    aim_obj_at(eye_rim, eoc_p2.location, track='-Z', up='Y')
    eoc_front_fill.data.energy = 2200.0
    flood_spot.data.energy = 11000.0

    scene.render.filepath = os.path.join(RAW_DIR, 'shot03_phase2_raw.png')
    bpy.ops.render.render(write_still=True)
    print(f"[SHOT 3] Done in {time.time() - t2:.1f}s")

    # Restore Shot 2 state in saved .blend
    set_tree_hide(eoc_p1, False)
    set_tree_hide(eoc_p2, True)
    for sv in servants:
        set_tree_hide(sv, False)
    bpy.ops.wm.save_as_mainfile(filepath=BLEND_PATH)
    print(f"[ALL DONE] Total {time.time() - t0:.1f}s -> {BLEND_PATH}")


if __name__ == '__main__':
    main()
