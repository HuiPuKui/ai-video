"""Fully Articulated, Animatable 3D Creeper Rig + Iconic MC Blocky Explosion Smoke!

Features:
- Authentic MC proportions (~1.66m tall, 1:1 with 1m voxel world & Xiaojiu v5):
  * 4 independent hip-pivoted legs (FL, FR, BL, BR) with built-in walk cycle helper
  * Articulated pelvis/body sway + leaning over pit edge
  * Articulated neck/head (free pitch/yaw/roll to peer straight down into 1x1 pit!)
- Crisp 16x16 nearest-neighbor pixel camo & face textures + subtle 3D recessed dark face blocks
- Per-instance animatable `set_creeper_fuse(rig, frame, swell=0..1, flash=0..1)`:
  * Smooth iconic MC body inflation/squash + blinding emissive white flash strobe!
- `create_mc_explosion_smoke` + `animate_mc_explosion_smoke`:
  * Iconic layered blocky white-gray MC explosion smoke cubes that billow across lens!
"""
import math
import random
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
    key_transform,
    key_visible,
)

TEX_DIR = Path(__file__).resolve().parent.parent / 'textures'


def _load_pixel_img(filename, non_color=False):
    path = str(TEX_DIR / filename)
    img = bpy.data.images.load(path, check_existing=True)
    if non_color:
        img.colorspace_settings.name = 'Non-Color'
    try:
        img.pack()
    except Exception:
        pass
    return img


def _make_creeper_mat(name, color_file, bump_file, flash_val_node_holder=None, shared_flash_val=None):
    """Build crisp pixel-art Creeper material with shared animatable white-flash fuse driver!"""
    mat = bpy.data.materials.new(name)
    nt = mat.node_tree
    nodes, links = nt.nodes, nt.links
    bsdf = nodes.get('Principled BSDF')

    tex_c = nodes.new('ShaderNodeTexImage')
    tex_c.image = _load_pixel_img(color_file, non_color=False)
    tex_c.interpolation = 'Closest'

    tex_b = nodes.new('ShaderNodeTexImage')
    tex_b.image = _load_pixel_img(bump_file, non_color=True)
    tex_b.interpolation = 'Closest'

    bump = nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = 0.22
    bump.inputs['Distance'].default_value = 0.012
    links.new(tex_b.outputs['Color'], bump.inputs['Height'])
    links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])

    flash = nodes.new('ShaderNodeValue')
    flash.name = 'FlashMix'
    flash.outputs[0].default_value = 0.0

    mix_col = nodes.new('ShaderNodeMix')
    mix_col.data_type = 'RGBA'
    mix_col.inputs['B'].default_value = (1.0, 1.0, 1.0, 1.0)
    links.new(flash.outputs[0], mix_col.inputs['Factor'])
    links.new(tex_c.outputs['Color'], mix_col.inputs['A'])
    links.new(mix_col.outputs['Result'], bsdf.inputs['Base Color'])

    bsdf.inputs['Emission Color'].default_value = (1.0, 1.0, 1.0, 1.0)
    em_mul = nodes.new('ShaderNodeMath')
    em_mul.operation = 'MULTIPLY'
    em_mul.inputs[1].default_value = 5.5
    links.new(flash.outputs[0], em_mul.inputs[0])
    links.new(em_mul.outputs['Value'], bsdf.inputs['Emission Strength'])

    bsdf.inputs['Roughness'].default_value = 0.58
    if 'Coat Weight' in bsdf.inputs:
        bsdf.inputs['Coat Weight'].default_value = 0.08
    return mat, flash


def _make_uv_beveled_box(name, size, bevel=0.014, loc=(0, 0, 0), mat_other=None, mat_front=None, parent=None, col=None):
    """Box with clean per-face [0,1] UVs facing upright (-Y front gets mat_front if provided) + micro-bevel."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    sx, sy, sz = size
    for v in bm.verts:
        v.co.x *= sx
        v.co.y *= sy
        v.co.z *= sz

    uv_layer = bm.loops.layers.uv.new('UVMap')
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    for f in bm.faces:
        n = f.normal
        # Assign front (-Y) material slot 1 if mat_front exists
        if mat_front is not None and n.y < -0.5:
            f.material_index = 1
        else:
            f.material_index = 0

        for loop in f.loops:
            co = loop.vert.co
            # Normalize local coordinates into [0,1] upright per face
            if abs(n.y) > 0.5:
                u = (co.x / sx) + 0.5
                if n.y > 0:
                    u = 1.0 - u
                v = (co.z / sz) + 0.5
            elif abs(n.x) > 0.5:
                u = (co.y / sy) + 0.5
                if n.x < 0:
                    u = 1.0 - u
                v = (co.z / sz) + 0.5
            else:
                u = (co.x / sx) + 0.5
                v = (co.y / sy) + 0.5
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

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc
    obj.rotation_mode = 'XYZ'
    if mat_other is not None:
        obj.data.materials.append(mat_other)
    if mat_front is not None:
        obj.data.materials.append(mat_front)
    set_smooth(obj)
    link_obj(obj, col)
    if parent is not None:
        obj.parent = parent
    return obj


def create_creeper(name='Creeper', col=None):
    """Build a fully animatable 3D Creeper (~1.66m tall, feet resting cleanly at Z=0)."""
    p = name + '_'
    m_skin, fl_skin = _make_creeper_mat(f'{p}skin_mat', 'creeper_skin.png', 'creeper_skin_bump.png')
    m_face, fl_face = _make_creeper_mat(f'{p}face_mat', 'creeper_face.png', 'creeper_face_bump.png')

    # Dark 3D inset feature material (also flashes white in sync with fuse!)
    m_dark = bpy.data.materials.new(f'{p}dark_face')
    nt = m_dark.node_tree
    nodes, links = nt.nodes, nt.links
    bsdf = nodes.get('Principled BSDF')
    fl_dark = nodes.new('ShaderNodeValue')
    fl_dark.name = 'FlashMix'
    fl_dark.outputs[0].default_value = 0.0
    mix_d = nodes.new('ShaderNodeMix')
    mix_d.data_type = 'RGBA'
    mix_d.inputs['A'].default_value = hex_to_rgba('#0B110B', 1.0)
    mix_d.inputs['B'].default_value = (1.0, 1.0, 1.0, 1.0)
    links.new(fl_dark.outputs[0], mix_d.inputs['Factor'])
    links.new(mix_d.outputs['Result'], bsdf.inputs['Base Color'])
    bsdf.inputs['Emission Color'].default_value = (1.0, 1.0, 1.0, 1.0)
    em_d = nodes.new('ShaderNodeMath')
    em_d.operation = 'MULTIPLY'
    em_d.inputs[1].default_value = 5.5
    links.new(fl_dark.outputs[0], em_d.inputs[0])
    links.new(em_d.outputs['Value'], bsdf.inputs['Emission Strength'])
    bsdf.inputs['Roughness'].default_value = 0.88
    if 'Specular IOR Level' in bsdf.inputs:
        bsdf.inputs['Specular IOR Level'].default_value = 0.12

    # Hierarchy: root -> swell_piv (handles iconic fuse inflation!) -> pelvis -> torso + 4 legs -> head
    root = make_empty(f'{p}root', (0, 0, 0), col=col)
    swell_piv = make_empty(f'{p}swell_piv', (0, 0, 0), parent=root, col=col)
    pelvis = make_empty(f'{p}pelvis', (0, 0, 0.40), parent=swell_piv, col=col)
    torso = make_empty(f'{p}torso', (0, 0, 0.0), parent=pelvis, col=col)
    neck = make_empty(f'{p}neck', (0, 0, 0.76), parent=torso, col=col)
    head = make_empty(f'{p}head', (0, 0, 0.0), parent=neck, col=col)

    # Tall iconic slender body
    _make_uv_beveled_box(
        f'{p}torso_mesh', (0.48, 0.28, 0.76), bevel=0.016,
        loc=(0, 0, 0.38), mat_other=m_skin, parent=torso, col=col,
    )

    # Iconic cube head with crisp face UV + subtle 3D dark eye/frown depth plaques!
    head_sz = 0.52
    _make_uv_beveled_box(
        f'{p}head_mesh', (head_sz, head_sz, head_sz), bevel=0.020,
        loc=(0, 0, head_sz * 0.5), mat_other=m_skin, mat_front=m_face, parent=head, col=col,
    )
    # Subtle 3D relief plaques hugging front face (-Y) for ultra-crisp cinematic shadow & readability!
    px = head_sz / 8.0
    fy = -head_sz * 0.5 - 0.002
    fz0 = head_sz * 0.5
    # Eyes (2x2 pixels each, centered at bx=1.5 and bx=5.5, by=2.5 from top)
    for ex_idx in (-2.0, 2.0):
        make_rbox(
            f'{p}eye3d_{ex_idx}', (px * 1.92, 0.014, px * 1.92), bevel=0.003, segments=1,
            loc=(ex_idx * px, fy, fz0 + 1.5 * px), mat=m_dark, parent=head, col=col,
        )
    # Nose bridge + frown mouth center + 2 lower frown fangs
    make_rbox(f'{p}nose3d', (px * 1.92, 0.014, px * 1.05), bevel=0.003, segments=1, loc=(0, fy, fz0 - 0.0 * px), mat=m_dark, parent=head, col=col)
    make_rbox(f'{p}mouth3d', (px * 3.92, 0.014, px * 1.92), bevel=0.003, segments=1, loc=(0, fy, fz0 - 1.5 * px), mat=m_dark, parent=head, col=col)
    for fx_idx in (-1.5, 1.5):
        make_rbox(
            f'{p}fang3d_{fx_idx}', (px * 0.96, 0.014, px * 1.05), bevel=0.003, segments=1,
            loc=(fx_idx * px, fy, fz0 - 2.95 * px), mat=m_dark, parent=head, col=col,
        )

    # 4 Independent Animated Legs (FL, FR, BL, BR)
    legs = {}
    leg_specs = (
        ('FL',  0.135, -0.22),
        ('FR', -0.135, -0.22),
        ('BL',  0.135,  0.22),
        ('BR', -0.135,  0.22),
    )
    for lname, lx, ly in leg_specs:
        hip = make_empty(f'{p}leg_{lname}', (lx, ly, 0.0), parent=pelvis, col=col)
        _make_uv_beveled_box(
            f'{p}leg_mesh_{lname}', (0.24, 0.24, 0.40), bevel=0.014,
            loc=(0, 0, -0.20), mat_other=m_skin, parent=hip, col=col,
        )
        legs[lname] = hip

    return {
        'root': root,
        'swell_piv': swell_piv,
        'pelvis': pelvis,
        'torso': torso,
        'neck': neck,
        'head': head,
        'legs': legs,
        'flash_nodes': [fl_skin, fl_face, fl_dark],
    }


def set_creeper_pose(rig, frame, pelvis_loc=None, pelvis_rot=None, torso_rot=None, head_rot=None, legs_deg=None):
    """Set Creeper pose at a keyframe (angles in degrees)."""
    if pelvis_loc is not None:
        key_transform(rig['pelvis'], frame, loc=pelvis_loc)
    if pelvis_rot is not None:
        key_transform(rig['pelvis'], frame, rot=tuple(math.radians(a) for a in pelvis_rot))
    if torso_rot is not None:
        key_transform(rig['torso'], frame, rot=tuple(math.radians(a) for a in torso_rot))
    if head_rot is not None:
        key_transform(rig['head'], frame, rot=tuple(math.radians(a) for a in head_rot))
    if legs_deg is not None:
        for lname, ang in legs_deg.items():
            rot = (math.radians(ang), 0.0, 0.0) if isinstance(ang, (int, float)) else tuple(math.radians(a) for a in ang)
            key_transform(rig['legs'][lname], frame, rot=rot)


def set_creeper_fuse(rig, frame, swell=0.0, flash=0.0):
    """Animate iconic Creeper pre-explosion swelling + white strobe flash!"""
    sx = 1.0 + 0.34 * swell
    sy = 1.0 + 0.34 * swell
    sz = 1.0 - 0.11 * swell
    key_transform(rig['swell_piv'], frame, scale=(sx, sy, sz))
    for fn in rig['flash_nodes']:
        fn.outputs[0].default_value = flash
        fn.outputs[0].keyframe_insert('default_value', frame=frame)


def animate_creeper_walk(rig, start_frame, end_frame, step_frames=6, stride_deg=26.0, bob_z=0.035):
    """Generate classic MC 4-leg alternating Creeper waddle between start_frame and end_frame!"""
    f = start_frame
    phase = 0
    while f <= end_frame:
        s = stride_deg if (phase % 2 == 0) else -stride_deg
        sway = 3.5 if (phase % 2 == 0) else -3.5
        set_creeper_pose(
            rig, f,
            pelvis_loc=(0, 0, 0.40 + (bob_z if phase % 2 == 0 else 0.0)),
            torso_rot=(3.0, sway, 0.0),
            legs_deg={'FL': s, 'BR': s, 'FR': -s, 'BL': -s},
        )
        f += step_frames
        phase += 1


def create_mc_explosion_smoke(name='MC_ExploSmoke', center=(0, 0, 1.5), count=34, seed=42, col=None):
    """Iconic Minecraft blocky white-gray explosion smoke cubes for epic screen-fill transition!"""
    rng = random.Random(seed)
    root = make_empty(f'{name}_root', center, col=col)
    m_w1 = make_mat(f'{name}_white', '#F8FAFC', roughness=0.88, emission='#FFFFFF', emission_strength=0.35)
    m_w2 = make_mat(f'{name}_lgray', '#E2E8F0', roughness=0.90, emission='#E2E8F0', emission_strength=0.18)
    m_w3 = make_mat(f'{name}_mgray', '#CBD5E1', roughness=0.92)
    m_core = make_mat(f'{name}_flash', '#FEF08A', roughness=0.50, emission='#FEF08A', emission_strength=4.8)
    mats = [m_w1, m_w1, m_w2, m_w2, m_w3]

    puffs = []
    for i in range(count):
        # Distribute on expanding spherical shell + some central lens-filling puffs
        theta = rng.uniform(0, math.pi * 2.0)
        phi = rng.uniform(-math.pi * 0.45, math.pi * 0.45)
        dist = rng.uniform(0.35, 1.85) if i >= 5 else rng.uniform(0.05, 0.45)
        dir_vec = (math.cos(phi) * math.cos(theta), math.cos(phi) * math.sin(theta), math.sin(phi))
        base_sz = rng.uniform(0.38, 0.78)
        mat = m_core if i < 4 else rng.choice(mats)
        rot0 = (rng.uniform(0, 3.14), rng.uniform(0, 3.14), rng.uniform(0, 3.14))
        cube = make_rbox(
            f'{name}_puff_{i:02d}', (base_sz, base_sz, base_sz), bevel=base_sz * 0.08, segments=1,
            loc=(0, 0, 0), rot=rot0, mat=mat, parent=root, col=col,
        )
        cube.visible_shadow = False
        puffs.append({
            'obj': cube,
            'dir': dir_vec,
            'dist': dist,
            'rot0': rot0,
            'rot_spin': (rng.uniform(-1.5, 1.5), rng.uniform(-1.5, 1.5), rng.uniform(-1.5, 1.5)),
            'is_core': i < 4,
        })
    return {'root': root, 'puffs': puffs}


def animate_mc_explosion_smoke(smoke, start_frame, peak_frame, clear_frame, spread=2.2):
    """Animate blocky MC explosion burst: hidden -> explosive billow filling screen -> scatter clear!"""
    for p in smoke['puffs']:
        obj = p['obj']
        dx, dy, dz = p['dir']
        d = p['dist'] * spread
        r0 = p['rot0']
        sp = p['rot_spin']

        key_visible(obj, start_frame - 1, False)
        key_transform(obj, start_frame - 1, loc=(0, 0, 0), scale=0.01)

        key_visible(obj, start_frame, True)
        key_transform(obj, start_frame, loc=(dx * 0.12, dy * 0.12, dz * 0.12), rot=r0, scale=0.28)

        # Peak screen-filling blocky white billow!
        pk_scale = 0.05 if p['is_core'] else 1.85
        key_transform(
            obj, peak_frame,
            loc=(dx * d * 0.72, dy * d * 0.72, dz * d * 0.72),
            rot=(r0[0] + sp[0], r0[1] + sp[1], r0[2] + sp[2]),
            scale=pk_scale,
        )
        if p['is_core']:
            key_visible(obj, min(start_frame + 4, peak_frame), False)

        # Scatter & shrink out cleanly into next shot!
        key_transform(
            obj, clear_frame,
            loc=(dx * d * 1.45, dy * d * 1.45, dz * d * 1.45 + 0.45),
            rot=(r0[0] + sp[0] * 2.2, r0[1] + sp[1] * 2.2, r0[2] + sp[2] * 2.2),
            scale=0.01,
        )
        key_visible(obj, clear_frame + 1, False)
