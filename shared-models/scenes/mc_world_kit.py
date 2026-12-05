"""Modular, High-Craft Reusable Minecraft Block, Forest, Pit & Props Kit (EP08-EP17+).

- Uses our CC0-clean 16x16 pixel textures + paired height/bump maps (`Closest` interpolation)
- Instanced beveled voxel block meshes (`bevel=0.018m`) so 300+ blocks build in <0.2s
  and catch lush warm cinematic edge highlights in Blender 5.3 EEVEE!
- Includes:
  * Blocks: grass, dirt, oak_log, oak_leaves, cobblestone, oak_planks, crate
  * Modular Oak Tree (`base_log` separate from `upper_tree` for 4-ton fall physics!)
  * Sunlit MC Meadow + Stepped Hills + Blocky Clouds + Sun + 1x1x2 Dig-3-Fill-1 Dirt Pit
  * Survival Props: Glowing Torch (with pixel flame & warm light), Stick, Cobblestone Rock, Water Bucket
"""
import math
from pathlib import Path
import bpy
import bmesh
from b_utils import (
    hex_to_rgba,
    link_obj,
    set_smooth,
    make_empty,
    make_rbox,
    make_mat,
    add_light,
)

TEX_DIR = Path(__file__).resolve().parent.parent / 'textures'


def _load_img(filename, non_color=False):
    path = str(TEX_DIR / filename)
    img = bpy.data.images.load(path, check_existing=True)
    if non_color:
        img.colorspace_settings.name = 'Non-Color'
    try:
        img.pack()
    except Exception:
        pass
    return img


def get_voxel_mat(tex_name, roughness=0.72, bump_strength=0.18, coat=0.04):
    mat_name = f'MCMat_{tex_name}'
    if mat_name in bpy.data.materials:
        return bpy.data.materials[mat_name]
    mat = bpy.data.materials.new(mat_name)
    nt = mat.node_tree
    nodes, links = nt.nodes, nt.links
    bsdf = nodes.get('Principled BSDF')

    tex_c = nodes.new('ShaderNodeTexImage')
    tex_c.image = _load_img(f'{tex_name}.png', non_color=False)
    tex_c.interpolation = 'Closest'
    tex_c.extension = 'EXTEND'
    links.new(tex_c.outputs['Color'], bsdf.inputs['Base Color'])

    bump_path = TEX_DIR / f'{tex_name}_bump.png'
    if bump_path.exists():
        tex_b = nodes.new('ShaderNodeTexImage')
        tex_b.image = _load_img(f'{tex_name}_bump.png', non_color=True)
        tex_b.interpolation = 'Closest'
        tex_b.extension = 'EXTEND'
        bump = nodes.new('ShaderNodeBump')
        bump.inputs['Strength'].default_value = bump_strength
        bump.inputs['Distance'].default_value = 0.015
        links.new(tex_b.outputs['Color'], bump.inputs['Height'])
        links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])

    bsdf.inputs['Roughness'].default_value = roughness
    if 'Coat Weight' in bsdf.inputs and coat > 0:
        bsdf.inputs['Coat Weight'].default_value = coat
    return mat


def _get_block_mesh(block_type, bevel=0.010):
    """Build or reuse a 1m x 1m x 1m beveled cube mesh with exact upright per-face UVs & materials."""
    mesh_name = f'MCMesh_{block_type}'
    if mesh_name in bpy.data.meshes:
        return bpy.data.meshes[mesh_name]

    # Material slots per block type: [side, top, bottom, front]
    if block_type == 'grass':
        mats = [
            get_voxel_mat('grass_side', roughness=0.76, bump_strength=0.20),
            get_voxel_mat('grass_top', roughness=0.72, bump_strength=0.20),
            get_voxel_mat('dirt', roughness=0.82, bump_strength=0.22),
        ]
        slot_map = {'side': 0, 'top': 1, 'bottom': 2, 'front': 0}
    elif block_type == 'oak_log':
        mats = [
            get_voxel_mat('oak_log_side', roughness=0.78, bump_strength=0.25),
            get_voxel_mat('oak_log_top', roughness=0.72, bump_strength=0.18),
        ]
        slot_map = {'side': 0, 'top': 1, 'bottom': 1, 'front': 0}
    elif block_type == 'crate':
        mats = [
            get_voxel_mat('crate_side', roughness=0.62, bump_strength=0.22, coat=0.08),
            get_voxel_mat('crate_front', roughness=0.58, bump_strength=0.24, coat=0.10),
        ]
        slot_map = {'side': 0, 'top': 0, 'bottom': 0, 'front': 1}
    else:
        rough = 0.78 if block_type in ('dirt', 'cobblestone') else 0.68
        mats = [get_voxel_mat(block_type, roughness=rough, bump_strength=0.22)]
        slot_map = {'side': 0, 'top': 0, 'bottom': 0, 'front': 0}

    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    uv_layer = bm.loops.layers.uv.new('UVMap')
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    for f in bm.faces:
        n = f.normal
        if n.z > 0.5:
            f.material_index = slot_map['top']
        elif n.z < -0.5:
            f.material_index = slot_map['bottom']
        elif n.y < -0.5:
            f.material_index = slot_map['front']
        else:
            f.material_index = slot_map['side']

        for loop in f.loops:
            co = loop.vert.co
            if abs(n.y) > 0.5:
                u = co.x + 0.5
                if n.y > 0:
                    u = 1.0 - u
                v = co.z + 0.5
            elif abs(n.x) > 0.5:
                u = co.y + 0.5
                if n.x < 0:
                    u = 1.0 - u
                v = co.z + 0.5
            else:
                u = co.x + 0.5
                v = co.y + 0.5
            loop[uv_layer].uv = (u, v)

    if bevel > 0.0005:
        bmesh.ops.bevel(
            bm,
            geom=list(bm.edges),
            offset=bevel,
            offset_type='OFFSET',
            segments=2,
            profile=0.55,
            affect='EDGES',
            clamp_overlap=True,
        )

    mesh = bpy.data.meshes.new(mesh_name)
    bm.to_mesh(mesh)
    bm.free()
    for m in mats:
        mesh.materials.append(m)
    if mesh.polygons:
        mesh.polygons.foreach_set('use_smooth', [True] * len(mesh.polygons))
        mesh.update()
    return mesh


def make_voxel_block(block_type, grid_loc=(0, 0, 0), name=None, scale=1.0, rot=(0, 0, 0), parent=None, col=None):
    """Place a 1m beveled voxel block centered at (gx, gy, gz + 0.5) so Z=0 is the exact top of layer -1!"""
    mesh = _get_block_mesh(block_type)
    gx, gy, gz = grid_loc
    obj_name = name or f'Blk_{block_type}_{gx}_{gy}_{gz}'
    obj = bpy.data.objects.new(obj_name, mesh)
    obj.location = (gx, gy, gz + 0.5)
    obj.rotation_mode = 'XYZ'
    obj.rotation_euler = rot
    obj.scale = (scale, scale, scale) if isinstance(scale, (int, float)) else scale
    link_obj(obj, col)
    if parent is not None:
        obj.parent = parent
    return obj


def build_oak_tree(name='OakTree', base_xy=(0, 0), base_z=0, trunk_h=4, col=None):
    """Build a classic MC oak tree with `base_log` separated from `upper_tree` for 4-ton fall physics!"""
    bx, by = base_xy
    root = make_empty(f'{name}_root', (bx, by, base_z), col=col)
    base_log = make_voxel_block('oak_log', (0, 0, 0), name=f'{name}_base_log', parent=root, col=col)

    upper = make_empty(f'{name}_upper_tree', (0, 0, 1.0), parent=root, col=col)
    # Upper trunk logs
    for z in range(trunk_h - 1):
        make_voxel_block('oak_log', (0, 0, z), name=f'{name}_log_{z+1}', parent=upper, col=col)

    # Classic lush MC oak canopy (5x5x2 lower layers + 3x3x2 crown layers, skipping corners naturally!)
    top_z = trunk_h - 2
    for dz in (0, 1):
        for dx in range(-2, 3):
            for dy in range(-2, 3):
                if dx == 0 and dy == 0 and dz == 0:
                    continue
                if abs(dx) == 2 and abs(dy) == 2 and (dz == 1 or (dx + dy) % 4 == 0):
                    continue
                make_voxel_block('oak_leaves', (dx, dy, top_z + dz), name=f'{name}_lf_{dx}_{dy}_{dz}', parent=upper, col=col)
    for dz in (2, 3):
        for dx in range(-1, 2):
            for dy in range(-1, 2):
                if dz == 3 and abs(dx) == 1 and abs(dy) == 1:
                    continue
                make_voxel_block('oak_leaves', (dx, dy, top_z + dz), name=f'{name}_top_{dx}_{dy}_{dz}', parent=upper, col=col)

    return {'root': root, 'base_log': base_log, 'upper_tree': upper}


def make_mc_flower(name, loc, flower_type='poppy', col=None):
    """Cute chunky voxel poppy or dandelion to bring the meadow to life!"""
    root = make_empty(name, loc, col=col)
    m_stem = make_mat('MC_FlowerStem', '#3D8C2B', roughness=0.70)
    m_petal = make_mat(f'MC_Flower_{flower_type}', '#EF4444' if flower_type == 'poppy' else '#FACC15', roughness=0.45)
    m_ctr = make_mat(f'MC_FlowerCtr_{flower_type}', '#1F2937' if flower_type == 'poppy' else '#EA580C', roughness=0.45)
    make_rbox(f'{name}_st', (0.07, 0.07, 0.30), bevel=0.01, segments=1, loc=(0, 0, 0.15), mat=m_stem, parent=root, col=col)
    make_rbox(f'{name}_lf', (0.18, 0.06, 0.06), bevel=0.01, segments=1, loc=(0.05, 0, 0.14), rot=(0, -0.3, 0.4), mat=m_stem, parent=root, col=col)
    make_rbox(f'{name}_p1', (0.22, 0.22, 0.12), bevel=0.02, segments=1, loc=(0, 0, 0.33), mat=m_petal, parent=root, col=col)
    make_rbox(f'{name}_c', (0.09, 0.09, 0.13), bevel=0.015, segments=1, loc=(0, 0, 0.34), mat=m_ctr, parent=root, col=col)
    return root


def make_mc_torch(name='MCTorch', loc=(0, 0, 0), rot=(0, 0, 0), with_light=True, light_energy=45.0, parent=None, col=None):
    """Classic chunky beveled MC torch with glowing pixel flame & optional warm point light!"""
    root = make_empty(name, loc, rot=rot, parent=parent, col=col)
    m_wood = make_mat('MC_TorchWood', '#8B5A2B', roughness=0.72)
    m_coal = make_mat('MC_TorchCoal', '#1E1B18', roughness=0.80)
    m_fl_out = make_mat('MC_FlameOut', '#F97316', roughness=0.20, emission='#FB923C', emission_strength=6.5)
    m_fl_in = make_mat('MC_FlameIn', '#FEF08A', roughness=0.10, emission='#FEF08A', emission_strength=10.0)

    make_rbox(f'{name}_stick', (0.10, 0.10, 0.56), bevel=0.012, segments=1, loc=(0, 0, 0.28), mat=m_wood, parent=root, col=col)
    make_rbox(f'{name}_head', (0.115, 0.115, 0.11), bevel=0.012, segments=1, loc=(0, 0, 0.56), mat=m_coal, parent=root, col=col)
    fl1 = make_rbox(f'{name}_flame1', (0.13, 0.13, 0.14), bevel=0.020, segments=2, loc=(0, 0, 0.65), mat=m_fl_out, parent=root, col=col)
    fl2 = make_rbox(f'{name}_flame2', (0.075, 0.075, 0.09), bevel=0.015, segments=1, loc=(0, 0, 0.69), mat=m_fl_in, parent=root, col=col)
    fl1.visible_shadow = False
    fl2.visible_shadow = False

    light = None
    if with_light:
        light = add_light(f'{name}_light', kind='POINT', energy=light_energy, color='#FF9F43', loc=(0, 0, 0.78), size=0.18, col=col)
        light.parent = root
    return {'root': root, 'flame1': fl1, 'flame2': fl2, 'light': light}


def make_mc_stick(name='MCStick', loc=(0, 0, 0), rot=(0, 0, 0), parent=None, col=None):
    m_wood = make_mat('MC_StickWood', '#9A6332', roughness=0.68)
    return make_rbox(name, (0.065, 0.065, 0.64), bevel=0.012, segments=2, loc=loc, rot=rot, mat=m_wood, parent=parent, col=col)


def make_mc_water_bucket(name='MCWaterBucket', loc=(0, 0, 0), rot=(0, 0, 0), parent=None, col=None):
    """Iconic chunky beveled iron bucket filled with bright shimmering MC water!"""
    root = make_empty(name, loc, rot=rot, parent=parent, col=col)
    m_iron = make_mat('MC_IronBucket', '#CBD5E1', roughness=0.28, metallic=0.82)
    m_rim = make_mat('MC_IronRim', '#94A3B8', roughness=0.30, metallic=0.85)
    m_water = make_mat('MC_BucketWater', '#38BDF8', roughness=0.08, coat=0.90, emission='#0EA5E9', emission_strength=0.45)
    make_rbox(f'{name}_body', (0.30, 0.30, 0.32), bevel=0.025, segments=2, loc=(0, 0, 0.16), taper_top=1.12, taper_bot=0.82, mat=m_iron, parent=root, col=col)
    make_rbox(f'{name}_rim', (0.35, 0.35, 0.055), bevel=0.012, segments=2, loc=(0, 0, 0.31), mat=m_rim, parent=root, col=col)
    make_rbox(f'{name}_water', (0.28, 0.28, 0.045), bevel=0.010, segments=2, loc=(0, 0, 0.315), mat=m_water, parent=root, col=col)
    # Chunky handle arch
    for sx in (-0.175, 0.175):
        make_rbox(f'{name}_hs_{sx}', (0.032, 0.032, 0.18), bevel=0.008, segments=1, loc=(sx, 0, 0.39), mat=m_rim, parent=root, col=col)
    make_rbox(f'{name}_htop', (0.38, 0.034, 0.034), bevel=0.008, segments=1, loc=(0, 0, 0.48), mat=m_rim, parent=root, col=col)
    return root


def make_mc_cobble_chunk(name='MCCobbleChunk', loc=(0, 0, 0), parent=None, col=None):
    return make_voxel_block('cobblestone', (0, 0, -0.5), name=name, scale=0.38, parent=parent, col=col)


def build_sky_clouds_and_sun(scene, night=False, col=None):
    """Build crisp vibrant Minecraft sky gradient + chunky white blocky clouds + square sun/moon!"""
    world = scene.world or bpy.data.worlds.new('MCWorld')
    scene.world = world
    nt = world.node_tree
    nodes, links = nt.nodes, nt.links
    nodes.clear()

    out = nodes.new('ShaderNodeOutputWorld')
    bg = nodes.new('ShaderNodeBackground')
    tc = nodes.new('ShaderNodeTexCoord')
    sep = nodes.new('ShaderNodeSeparateXYZ')
    ramp = nodes.new('ShaderNodeValToRGB')

    elts = ramp.color_ramp.elements
    if not night:
        elts[0].position = 0.0
        elts[0].color = hex_to_rgba('#D8F3FF', 1.0)  # bright airy horizon
        elts[1].position = 0.55
        elts[1].color = hex_to_rgba('#3B9EFF', 1.0)  # vibrant clear MC daytime sky!
        e_mid = ramp.color_ramp.elements.new(0.20)
        e_mid.color = hex_to_rgba('#7CCBFF', 1.0)
        bg.inputs['Strength'].default_value = 1.15
    else:
        elts[0].position = 0.0
        elts[0].color = hex_to_rgba('#1B2644', 1.0)
        elts[1].position = 0.55
        elts[1].color = hex_to_rgba('#060B18', 1.0)
        bg.inputs['Strength'].default_value = 0.42

    links.new(tc.outputs['Generated'], sep.inputs['Vector'])
    links.new(sep.outputs['Z'], ramp.inputs['Fac'])
    links.new(ramp.outputs['Color'], bg.inputs['Color'])
    links.new(bg.outputs['Background'], out.inputs['Surface'])

    # Blocky MC Clouds floating high in background
    m_cloud = make_mat(
        'MC_Cloud', '#FFFFFF' if not night else '#334155',
        roughness=0.90,
        emission='#FFFFFF' if not night else '#475569',
        emission_strength=0.38 if not night else 0.12,
    )
    cloud_specs = [
        ((-8, 18, 12), (5.5, 2.8, 0.75)),
        ((7, 22, 13.5), (6.5, 3.2, 0.75)),
        ((-2, 26, 15), (4.8, 2.4, 0.70)),
        ((14, 15, 11.5), (4.2, 2.6, 0.70)),
    ]
    for ci, (cloc, csz) in enumerate(cloud_specs):
        c = make_rbox(f'MC_Cloud_{ci}', csz, bevel=0.06, segments=1, loc=cloc, mat=m_cloud, col=col)
        c.visible_shadow = False

    # Iconic Square Sun / Moon!
    m_cel = make_mat(
        'MC_SunMoon',
        '#FEF9C3' if not night else '#E2E8F0',
        roughness=0.2,
        emission='#FEF08A' if not night else '#CBD5E1',
        emission_strength=7.5 if not night else 4.5,
    )
    cel = make_rbox('MC_SunMoon', (2.6, 0.35, 2.6), bevel=0.04, segments=1, loc=(11, 28, 18), mat=m_cel, col=col)
    cel.visible_shadow = False


def build_mc_meadow_and_pit(col=None, pit_xy=(0, 0)):
    """Build lush rolling MC oak meadow + stepped hills + 1x1x2 dig-3-fill-1 dirt pit at pit_xy!"""
    px, py = pit_xy
    # Ground plane: 11x11 meadow around origin (X: -5..5, Y: -5..7)
    for gx in range(-5, 6):
        for gy in range(-4, 8):
            if (gx, gy) == (px, py):
                # Build the 1x1x2 dirt pit shaft going down to Z = -2!
                make_voxel_block('dirt', (gx, gy, -3), name='Pit_Floor', col=col)
                for dz in (-2, -1):
                    for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                        make_voxel_block('dirt', (gx + ox, gy + oy, dz), name=f'Pit_Wall_{ox}_{oy}_{dz}', col=col)
                continue
            # Slight natural MC stepped hill in background (gy >= 4)
            top_z = -1
            if gy >= 5 and (abs(gx) >= 2 or gy >= 6):
                top_z = 0
                make_voxel_block('dirt', (gx, gy, -1), col=col)
            if gy >= 7 and abs(gx) >= 3:
                top_z = 1
                make_voxel_block('dirt', (gx, gy, 0), col=col)
            make_voxel_block('grass', (gx, gy, top_z), col=col)

    # Hero Oak Tree + Background Forest Oak Trees!
    hero_tree = build_oak_tree('HeroOak', base_xy=(2, 2), base_z=0, trunk_h=4, col=col)
    build_oak_tree('BgOak_L', base_xy=(-4, 5), base_z=1, trunk_h=4, col=col)
    build_oak_tree('BgOak_R', base_xy=(4, 6), base_z=1, trunk_h=5, col=col)
    build_oak_tree('BgOak_Mid', base_xy=(-1, 7), base_z=1, trunk_h=4, col=col)

    # Decorative cobblestone outcrop + oak planks + starter wooden crate + flowers!
    make_voxel_block('cobblestone', (-3, 2, 0), name='Meadow_Cobble1', col=col)
    make_voxel_block('cobblestone', (-4, 2, 0), name='Meadow_Cobble2', col=col)
    make_voxel_block('cobblestone', (-4, 3, 0), name='Meadow_Cobble3', col=col)
    make_voxel_block('cobblestone', (-4, 3, 1), name='Meadow_Cobble4', col=col)
    crate = make_voxel_block('crate', (-2, 1, 0), name='StarterCrate', scale=0.88, rot=(0, 0, -0.22), col=col)
    crate.location.z = 0.44

    # Vibrant meadow flowers
    make_mc_flower('Flower_1', (-1.3, -1.2, 0.0), 'poppy', col=col)
    make_mc_flower('Flower_2', (1.4, -1.6, 0.0), 'dandelion', col=col)
    make_mc_flower('Flower_3', (3.3, 0.3, 0.0), 'poppy', col=col)
    make_mc_flower('Flower_4', (-2.4, 3.2, 0.0), 'dandelion', col=col)

    # Pit wall torch (mounted inside pit at Z = -0.8) + removable pit lid
    pit_torch = make_mc_torch('PitTorch', loc=(px - 0.40, py + 0.15, -1.1), rot=(0.0, 0.45, 0.0), with_light=True, light_energy=32.0, col=col)
    pit_lid = make_voxel_block('dirt', (px, py, -1), name='PitLid', col=col)

    return {
        'hero_tree': hero_tree,
        'crate': crate,
        'pit_torch': pit_torch,
        'pit_lid': pit_lid,
    }
