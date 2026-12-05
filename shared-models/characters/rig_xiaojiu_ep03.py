"""Xiaojiu EP03 Rig — Smooth Blind-Box Stylized Protagonist (upgraded from rig_xiaojiu_v4).
Preserves 100% of Xiaojiu's iconic Q-version silhouette, cyan hoodie, headphones, sculpted hair + ahoge,
and adds EP03-specific expressions & shaders:
- `deadpan` calm skeptical mouth (Shot 01 casual pre-bite face)
- `chew_full` cute munching mouth + animatable puffy cheek scale
- `serious_lockin` razor-sharp serious lock-in mouth (Shot 02 Hitchcock Dolly Zoom!)
- `awe_smile` bright amazed realization mouth (Shot 01 Beat 3 '诶，真记住了？')
- `BrainHeatMix` shader node on head skin for smooth 37°C -> 41.5°C boiling red overheat!
"""
import math
from pathlib import Path
import bpy
import bmesh
from b_utils import (
    hex_to_rgba,
    link_obj,
    set_smooth,
    make_mat,
    make_empty,
    make_rbox,
    make_sphere,
    make_capsule,
    make_cylinder,
    make_torus_arc,
    key_transform,
    key_visible,
)


def _make_curved_decal_y(name, tex_path, width=0.178, height=0.089, curve_x=0.014, curve_z=0.005, loc=(0, 0, 0), parent=None, col=None):
    nx, nz = 24, 12
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new('UVMap')
    grid = []
    for iz in range(nz + 1):
        v = iz / nz
        vz = (v - 0.5) * height
        vn = (v - 0.5) * 2.0
        row = []
        for ix in range(nx + 1):
            u = ix / nx
            vx = (u - 0.5) * width
            un = (u - 0.5) * 2.0
            vy = curve_x * (un * un) + curve_z * (vn * vn)
            row.append(bm.verts.new((vx, vy, vz)))
        grid.append(row)
    for iz in range(nz):
        for ix in range(nx):
            f = bm.faces.new((grid[iz][ix], grid[iz][ix + 1], grid[iz + 1][ix + 1], grid[iz + 1][ix]))
            uvs = (
                (ix / nx, iz / nz),
                ((ix + 1) / nx, iz / nz),
                ((ix + 1) / nx, (iz + 1) / nz),
                (ix / nx, (iz + 1) / nz),
            )
            for loop, uv in zip(f.loops, uvs):
                loop[uv_layer].uv = uv
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        if f.normal.y > 0:
            f.normal_flip()
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()

    mat = bpy.data.materials.new(f'{name}_mat')
    nt = mat.node_tree
    nodes, links = nt.nodes, nt.links
    bsdf = nodes.get('Principled BSDF')
    if Path(tex_path).exists():
        tex = nodes.new('ShaderNodeTexImage')
        img = bpy.data.images.load(str(tex_path), check_existing=True)
        try:
            img.pack()
        except Exception:
            pass
        tex.image = img
        tex.extension = 'CLIP'
        links.new(tex.outputs['Color'], bsdf.inputs['Base Color'])
        links.new(tex.outputs['Alpha'], bsdf.inputs['Alpha'])
        links.new(tex.outputs['Color'], bsdf.inputs['Emission Color'])
        bsdf.inputs['Emission Strength'].default_value = 0.16
    bsdf.inputs['Roughness'].default_value = 0.22
    if 'Coat Weight' in bsdf.inputs:
        bsdf.inputs['Coat Weight'].default_value = 0.18
    if hasattr(mat, 'surface_render_method'):
        mat.surface_render_method = 'BLENDED'

    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc
    obj.data.materials.append(mat)
    obj.visible_shadow = False
    set_smooth(obj)
    link_obj(obj, col)
    if parent is not None:
        obj.parent = parent
    return obj


def _make_extruded_poly_y(name, pts_xz, depth=0.018, bevel=0.004, loc=(0, 0, 0), mat=None, parent=None, col=None):
    bm = bmesh.new()
    hd = depth * 0.5
    vf = [bm.verts.new((x, -hd, z)) for x, z in pts_xz]
    vb = [bm.verts.new((x, hd, z)) for x, z in pts_xz]
    bm.faces.new(vf)
    bm.faces.new(list(reversed(vb)))
    n = len(pts_xz)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((vf[i], vb[i], vb[j], vf[j]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if bevel > 0.0005:
        bmesh.ops.bevel(
            bm, geom=list(bm.edges), offset=bevel, offset_type='OFFSET',
            segments=2, profile=0.55, affect='EDGES', clamp_overlap=True,
        )
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc
    if mat is not None:
        obj.data.materials.append(mat)
    set_smooth(obj)
    link_obj(obj, col)
    if parent is not None:
        obj.parent = parent
    return obj


def _huaji_eye_pts(rx=0.072, rz_top=0.044, rz_bot=0.040, arch_bot=0.046, pad=0.0, n_pts=48):
    pts = []
    for i in range(n_pts):
        a = 2.0 * math.pi * i / n_pts
        ca, sa = math.cos(a), math.sin(a)
        x = (rx + pad) * ca
        if sa >= 0.0:
            z = (rz_top + pad) * sa + 0.010 * (1.0 - ca * ca)
        else:
            z = (rz_bot + pad) * sa + arch_bot * math.exp(-3.2 * ca * ca)
        pts.append((x, z))
    return pts


def _make_tri_prism(name, width=0.088, height=0.082, depth=0.026, bevel=0.008, loc=(0, 0, 0), mat=None, parent=None, col=None):
    bm = bmesh.new()
    hw, hh, hd = width * 0.5, height * 0.5, depth * 0.5
    pts = [(-hw, hh * 0.88), (hw, hh * 0.88), (0.0, -hh * 1.12)]
    vf = [bm.verts.new((x, -hd, z)) for x, z in pts]
    vb = [bm.verts.new((x, hd, z)) for x, z in pts]
    bm.faces.new((vf[0], vf[1], vf[2]))
    bm.faces.new((vb[2], vb[1], vb[0]))
    for i in range(3):
        j = (i + 1) % 3
        bm.faces.new((vf[i], vb[i], vb[j], vf[j]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if bevel > 0.0005:
        bmesh.ops.bevel(
            bm, geom=list(bm.edges), offset=bevel, offset_type='OFFSET',
            segments=3, profile=0.55, affect='EDGES', clamp_overlap=True,
        )
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc
    if mat is not None:
        obj.data.materials.append(mat)
    set_smooth(obj)
    link_obj(obj, col)
    if parent is not None:
        obj.parent = parent
    return obj


def _vis_rec(obj, vis, frame=None):
    if frame is None:
        obj.hide_render = not vis
        obj.hide_viewport = not vis
    else:
        key_visible(obj, frame, vis)
    for ch in obj.children:
        _vis_rec(ch, vis, frame)


def _make_head_skin_mat(name='XJ_HeadSkin'):
    """Smooth vinyl Pixar peach skin with animatable BrainHeatMix (0=normal -> 1=41.5°C boiling red!)."""
    mat = bpy.data.materials.new(name)
    nt = mat.node_tree
    nodes, links = nt.nodes, nt.links
    bsdf = nodes.get('Principled BSDF')

    heat = nodes.new('ShaderNodeValue')
    heat.name = 'BrainHeatMix'
    heat.outputs[0].default_value = 0.0

    mix_col = nodes.new('ShaderNodeMix')
    mix_col.data_type = 'RGBA'
    mix_col.inputs['A'].default_value = hex_to_rgba('#F6C9AA', 1.0)
    mix_col.inputs['B'].default_value = hex_to_rgba('#EF4444', 1.0)
    links.new(heat.outputs[0], mix_col.inputs['Factor'])
    links.new(mix_col.outputs['Result'], bsdf.inputs['Base Color'])

    bsdf.inputs['Emission Color'].default_value = hex_to_rgba('#FF451A', 1.0)
    em_mul = nodes.new('ShaderNodeMath')
    em_mul.operation = 'MULTIPLY'
    em_mul.inputs[1].default_value = 4.8
    links.new(heat.outputs[0], em_mul.inputs[0])
    links.new(em_mul.outputs['Value'], bsdf.inputs['Emission Strength'])

    bsdf.inputs['Roughness'].default_value = 0.46
    if 'Subsurface Weight' in bsdf.inputs:
        bsdf.inputs['Subsurface Weight'].default_value = 0.26
    if 'Subsurface Scale' in bsdf.inputs:
        bsdf.inputs['Subsurface Scale'].default_value = 0.025
    if 'Coat Weight' in bsdf.inputs:
        bsdf.inputs['Coat Weight'].default_value = 0.06
    return mat, heat


def create_xiaojiu_ep03(
    name='Xiaojiu',
    col=None,
    hoodie_hex='#0EA5E9',
    trim_hex='#38BDF8',
    shoe_hex='#0EA5E9',
    hair_hex='#151926',
    pants_hex='#1E293B',
    with_headphones=True,
    with_ahoge=True,
    headband_hex=None,
    cap_hex=None,
):
    """Build smooth blind-box Xiaojiu (or identically-structured Dorm Roommate / Classmate) for EP03 《记忆面包》."""
    p = name + '_'
    m_skin = make_mat(f'{p}skin', '#F6C9AA', roughness=0.46, sss=0.26, coat=0.06)
    m_head_skin, brain_heat = _make_head_skin_mat(f'{p}head_skin')
    m_hoodie = make_mat(f'{p}hoodie', hoodie_hex, roughness=0.56, coat=0.06)
    m_trim = make_mat(f'{p}trim', trim_hex, roughness=0.50, coat=0.08)
    m_white = make_mat(f'{p}white', '#F8FAFC', roughness=0.45, coat=0.08)
    m_pants = make_mat(f'{p}pants', pants_hex, roughness=0.55)
    m_shoe = make_mat(f'{p}shoe', shoe_hex, roughness=0.35, coat=0.22)
    m_hair = make_mat(f'{p}hair', hair_hex, roughness=0.36, coat=0.28, coat_roughness=0.22)
    m_dark = make_mat(f'{p}dark', '#111827', roughness=0.28, coat=0.18)
    m_metal = make_mat(f'{p}metal', '#CBD5E1', roughness=0.22, metallic=0.88)
    m_led = make_mat(f'{p}led', '#38BDF8', roughness=0.2, emission='#38BDF8', emission_strength=3.0)
    m_eye_w = make_mat(f'{p}eye_w', '#FFFFFF', roughness=0.10, coat=0.65)
    m_iris = make_mat(f'{p}iris', '#0B1224', roughness=0.06, coat=0.90)
    m_glint = make_mat(f'{p}glint', '#FFFFFF', roughness=0.05, emission='#FFFFFF', emission_strength=2.2)
    m_gold = make_mat(f'{p}gold_star', '#FACC15', roughness=0.15, emission='#FDE047', emission_strength=4.2)
    m_blush = make_mat(f'{p}blush', '#FB7185', roughness=0.55, alpha=0.52)
    m_mouth_in = make_mat(f'{p}mouth_in', '#58101E', roughness=0.42)
    m_tongue = make_mat(f'{p}tongue', '#F472B6', roughness=0.30)
    m_sweat = make_mat(f'{p}sweat', '#38BDF8', roughness=0.10, coat=0.85, emission='#7DD3FC', emission_strength=0.65)

    # ===== CORE HIERARCHY =====
    root = make_empty(f'{p}root', (0, 0, 0), col=col)
    pelvis = make_empty(f'{p}pelvis', (0, 0, 0.64), parent=root, col=col)
    torso = make_empty(f'{p}torso', (0, 0, 0.08), parent=pelvis, col=col)
    chest = make_empty(f'{p}chest', (0, 0, 0.24), parent=torso, col=col)
    neck = make_empty(f'{p}neck', (0, 0, 0.24), parent=chest, col=col)
    head = make_empty(f'{p}head', (0, 0, 0.08), parent=neck, col=col)
    head_sq = make_empty(f'{p}head_squash', (0, 0, 0.0), parent=head, col=col)

    # Pelvis & Hoodie Torso
    make_rbox(f'{p}pelvis_mesh', (0.44, 0.30, 0.16), bevel=0.065, loc=(0, 0, -0.02), mat=m_pants, parent=pelvis, col=col)
    make_rbox(f'{p}tee_hem', (0.47, 0.32, 0.09), bevel=0.035, loc=(0, 0, 0.03), mat=m_white, parent=torso, col=col)
    make_rbox(f'{p}hoodie_body', (0.50, 0.35, 0.44), bevel=0.10, segments=4, loc=(0, 0, 0.24), taper_top=0.90, taper_bot=1.02, mat=m_hoodie, parent=torso, col=col)
    make_rbox(f'{p}pocket', (0.32, 0.075, 0.15), bevel=0.032, loc=(0, -0.165, 0.14), taper_top=0.86, taper_bot=1.0, mat=m_trim, parent=torso, col=col)
    for sx in (-0.065, 0.065):
        make_capsule(f'{p}string_{sx}', 0.011, 0.13, loc=(sx, -0.172, 0.35), rot=(0.08, 0, 0), mat=m_white, parent=torso, col=col)
        make_cylinder(f'{p}aglet_{sx}', 0.013, 0.012, 0.032, loc=(sx, -0.178, 0.275), mat=m_metal, parent=torso, col=col)
    make_rbox(f'{p}hood_back', (0.36, 0.19, 0.17), bevel=0.075, loc=(0, 0.14, 0.45), rot=(0.25, 0, 0), mat=m_hoodie, parent=torso, col=col)
    make_rbox(f'{p}hood_rim', (0.34, 0.28, 0.07), bevel=0.03, loc=(0, 0.02, 0.465), mat=m_trim, parent=torso, col=col)

    # Signature Headphones (Xiaojiu only; omitted for roommates/classmates)
    if with_headphones:
        hp_grp = make_empty(f'{p}headphones', (0, 0.0, 0.475), parent=torso, col=col)
        make_torus_arc(f'{p}hp_band', 0.19, 0.024, -math.pi * 0.22, math.pi * 1.22, loc=(0, 0.01, 0.01), rot=(0.14, 0, 0), mat=m_dark, parent=hp_grp, col=col)
        for side, sx in (('L', 1), ('R', -1)):
            make_cylinder(f'{p}hp_hinge_{side}', 0.018, 0.018, 0.055, loc=(sx * 0.17, -0.10, -0.025), rot=(0.35, sx * 0.25, 0), mat=m_metal, parent=hp_grp, col=col)
            make_cylinder(f'{p}hp_cup_{side}', 0.068, 0.060, 0.055, bevel=0.018, loc=(sx * 0.16, -0.145, -0.055), rot=(math.pi * 0.42, 0, sx * 0.45), mat=m_dark, parent=hp_grp, col=col)
            make_torus_arc(f'{p}hp_led_{side}', 0.044, 0.008, 0, math.pi * 2.0, major_seg=20, loc=(sx * 0.165, -0.165, -0.058), rot=(math.pi * 0.42, 0, sx * 0.45), mat=m_led, parent=hp_grp, col=col)

    make_cylinder(f'{p}neck_mesh', 0.082, 0.076, 0.14, segments=16, loc=(0, 0, 0.02), mat=m_skin, parent=neck, col=col)

    # ===== ARMS =====
    arms = {}
    for side, sx in (('L', 1), ('R', -1)):
        sh = make_empty(f'{p}shoulder_{side}', (sx * 0.295, 0.0, 0.19), parent=chest, col=col)
        make_sphere(f'{p}sh_cap_{side}', 0.090, loc=(0, 0, -0.01), mat=m_hoodie, parent=sh, col=col)
        make_rbox(f'{p}uarm_{side}', (0.165, 0.165, 0.25), bevel=0.062, loc=(0, 0, -0.12), mat=m_hoodie, parent=sh, col=col)
        el = make_empty(f'{p}elbow_{side}', (0, 0, -0.235), parent=sh, col=col)
        make_sphere(f'{p}el_cap_{side}', 0.076, loc=(0, 0, 0), mat=m_hoodie, parent=el, col=col)
        make_rbox(f'{p}farm_{side}', (0.150, 0.150, 0.22), bevel=0.058, loc=(0, 0, -0.105), taper_top=1.0, taper_bot=0.90, mat=m_hoodie, parent=el, col=col)
        make_rbox(f'{p}cuff_{side}', (0.146, 0.146, 0.048), bevel=0.020, loc=(0, 0, -0.205), mat=m_white, parent=el, col=col)
        hd = make_empty(f'{p}hand_{side}', (0, 0, -0.235), parent=el, col=col)
        make_rbox(f'{p}palm_{side}', (0.115, 0.105, 0.125), bevel=0.048, loc=(0, 0, -0.055), mat=m_skin, parent=hd, col=col)
        thumb = make_empty(f'{p}thumb_piv_{side}', (-sx * 0.052, -0.025, -0.032), parent=hd, col=col)
        make_capsule(f'{p}thumb_{side}', 0.026, 0.046, loc=(0, -0.012, -0.018), rot=(0.40, sx * 0.45, 0), mat=m_skin, parent=thumb, col=col)
        prop_socket = make_empty(f'{p}prop_socket_{side}', (0, -0.04, -0.075), parent=hd, col=col)
        arms[side] = {'shoulder': sh, 'elbow': el, 'hand': hd, 'thumb': thumb, 'prop_socket': prop_socket}

    # ===== LEGS =====
    legs = {}
    for side, sx in (('L', 1), ('R', -1)):
        hp = make_empty(f'{p}hip_{side}', (sx * 0.135, 0.0, -0.04), parent=pelvis, col=col)
        make_sphere(f'{p}hip_cap_{side}', 0.095, loc=(0, 0, -0.01), mat=m_pants, parent=hp, col=col)
        make_rbox(f'{p}thigh_{side}', (0.19, 0.195, 0.27), bevel=0.068, loc=(0, 0, -0.135), mat=m_pants, parent=hp, col=col)
        kn = make_empty(f'{p}knee_{side}', (0, 0, -0.265), parent=hp, col=col)
        make_sphere(f'{p}kn_cap_{side}', 0.086, loc=(0, 0, 0), mat=m_pants, parent=kn, col=col)
        make_rbox(f'{p}shin_{side}', (0.175, 0.180, 0.255), bevel=0.064, loc=(0, 0, -0.125), taper_top=1.0, taper_bot=0.88, mat=m_pants, parent=kn, col=col)
        ft = make_empty(f'{p}foot_{side}', (0, 0, -0.245), parent=kn, col=col)
        make_rbox(f'{p}sole_{side}', (0.185, 0.285, 0.055), bevel=0.022, loc=(0, -0.042, -0.062), mat=m_white, parent=ft, col=col)
        make_rbox(f'{p}shoe_up_{side}', (0.172, 0.255, 0.082), bevel=0.036, loc=(0, -0.035, -0.018), taper_top=0.88, mat=m_shoe, parent=ft, col=col)
        make_rbox(f'{p}lace_{side}', (0.09, 0.075, 0.022), bevel=0.008, loc=(0, -0.095, 0.022), rot=(0.25, 0, 0), mat=m_white, parent=ft, col=col)
        legs[side] = {'hip': hp, 'knee': kn, 'foot': ft}

    # ===== HEAD, SCULPTED HAIR & PIXAR EXPRESSIVE FACE =====
    hz = 0.235
    make_rbox(f'{p}head_mesh', (0.54, 0.50, 0.47), bevel=0.165, segments=4, loc=(0, 0, hz), taper_top=0.96, taper_bot=1.02, mat=m_head_skin, parent=head_sq, col=col)
    for side, sx in (('L', 1), ('R', -1)):
        make_sphere(f'{p}ear_{side}', 0.068, scale=(0.55, 0.72, 0.95), loc=(sx * 0.272, 0.015, hz - 0.02), mat=m_head_skin, parent=head_sq, col=col)
    make_sphere(f'{p}nose', 0.032, scale=(1.15, 0.85, 0.90), loc=(0, -0.258, hz - 0.035), mat=m_head_skin, parent=head_sq, col=col)

    # Puffy chewing cheeks (hidden/tiny unless chewing bread!)
    cheeks = {}
    for side, sx in (('L', 1), ('R', -1)):
        ck = make_sphere(f'{p}puffy_cheek_{side}', 0.072, scale=(1.05, 0.85, 0.92), loc=(sx * 0.165, -0.175, hz - 0.088), mat=m_head_skin, parent=head_sq, col=col)
        cheeks[side] = ck

    # Hair + Ahoge
    hair_grp = make_empty(f'{p}hair_grp', (0, 0, hz), parent=head_sq, col=col)
    make_rbox(f'{p}hair_crown', (0.575, 0.535, 0.25), bevel=0.12, segments=4, loc=(0, 0.025, 0.165), mat=m_hair, parent=hair_grp, col=col)
    make_rbox(f'{p}hair_back', (0.565, 0.24, 0.34), bevel=0.10, segments=3, loc=(0, 0.175, 0.015), mat=m_hair, parent=hair_grp, col=col)
    for side, sx in (('L', 1), ('R', -1)):
        make_rbox(f'{p}sideburn_{side}', (0.075, 0.16, 0.22), bevel=0.032, loc=(sx * 0.268, 0.04, 0.04), mat=m_hair, parent=hair_grp, col=col)
    make_rbox(f'{p}fringe_L', (0.30, 0.078, 0.118), bevel=0.035, loc=(-0.10, -0.212, 0.160), rot=(0.12, 0.12, 0.06), mat=m_hair, parent=hair_grp, col=col)
    make_rbox(f'{p}fringe_R', (0.24, 0.078, 0.112), bevel=0.035, loc=(0.15, -0.210, 0.156), rot=(0.12, -0.18, -0.08), mat=m_hair, parent=hair_grp, col=col)
    make_rbox(f'{p}fringe_center', (0.13, 0.065, 0.102), bevel=0.028, loc=(0.035, -0.224, 0.138), rot=(0.14, -0.20, -0.04), mat=m_hair, parent=hair_grp, col=col)
    if with_ahoge:
        make_torus_arc(f'{p}ahoge', 0.082, 0.022, -0.25, math.pi * 0.80, major_seg=14, loc=(0.02, -0.02, 0.282), rot=(math.pi * 0.45, 0.15, 0.35), mat=m_hair, parent=hair_grp, col=col)
    if headband_hex:
        m_band = make_mat(f'{p}headband', headband_hex, roughness=0.45, coat=0.08)
        make_rbox(f'{p}band_ring', (0.59, 0.55, 0.058), bevel=0.018, segments=3, loc=(0, 0.01, 0.115), mat=m_band, parent=hair_grp, col=col)
        make_rbox(f'{p}band_tail1', (0.14, 0.036, 0.046), bevel=0.012, loc=(-0.32, 0.08, 0.105), rot=(0, 0.25, -0.35), mat=m_band, parent=hair_grp, col=col)
        make_rbox(f'{p}band_tail2', (0.12, 0.034, 0.042), bevel=0.012, loc=(-0.31, 0.10, 0.055), rot=(0, 0.55, -0.45), mat=m_band, parent=hair_grp, col=col)
    if cap_hex:
        m_cap = make_mat(f'{p}cap', cap_hex, roughness=0.48, coat=0.10)
        make_rbox(f'{p}cap_dome', (0.585, 0.545, 0.19), bevel=0.095, segments=4, loc=(0, 0.02, 0.215), mat=m_cap, parent=hair_grp, col=col)
        make_rbox(f'{p}cap_brim', (0.36, 0.22, 0.036), bevel=0.014, loc=(0, 0.30, 0.145), rot=(0.20, 0, 0), mat=m_cap, parent=hair_grp, col=col)

    # ===== EYES + STAR SPARKLES =====
    face = {'eyes': {}, 'brows': {}, 'blush': {}, 'cheeks': cheeks, 'mouths': {}, 'fx': {}}
    for side, sx in (('L', 1), ('R', -1)):
        eye_grp = make_empty(f'{p}eye_grp_{side}', (sx * 0.116, -0.246, hz - 0.015), parent=head_sq, col=col)
        sclera = make_sphere(f'{p}sclera_{side}', 0.064, scale=(0.98, 0.34, 1.08), mat=m_eye_w, parent=eye_grp, col=col)
        make_torus_arc(
            f'{p}lash_{side}', major_r=0.062, minor_r=0.010,
            arc_start=math.pi * 0.16, arc_end=math.pi * 0.84, major_seg=14,
            loc=(0, -0.012, 0.004), rot=(math.pi / 2, 0, 0),
            mat=m_dark, parent=eye_grp, col=col,
        )
        pupil_piv = make_empty(f'{p}pupil_piv_{side}', (0, -0.014, -0.002), parent=eye_grp, col=col)
        make_sphere(f'{p}iris_{side}', 0.044, scale=(0.95, 0.34, 1.06), mat=m_iris, parent=pupil_piv, col=col)
        make_sphere(f'{p}glint1_{side}', 0.014, scale=(1, 0.5, 1), loc=(-0.013, -0.013, 0.015), mat=m_glint, parent=pupil_piv, col=col)
        make_sphere(f'{p}glint2_{side}', 0.007, scale=(1, 0.5, 1), loc=(0.012, -0.012, -0.013), mat=m_glint, parent=pupil_piv, col=col)

        star = make_empty(f'{p}star_{side}', (0, -0.016, 0), parent=pupil_piv, col=col)
        make_rbox(f'{p}star_v_{side}', (0.018, 0.012, 0.072), bevel=0.004, mat=m_gold, parent=star, col=col)
        make_rbox(f'{p}star_h_{side}', (0.072, 0.012, 0.018), bevel=0.004, mat=m_gold, parent=star, col=col)

        sq_arc = make_empty(f'{p}sq_arc_{side}', (sx * 0.116, -0.262, hz - 0.015), parent=head_sq, col=col)
        make_capsule(f'{p}sq_a1_{side}', 0.011, 0.062, loc=(0, 0, 0.015), rot=(0, math.pi / 2 - sx * 0.42, 0), mat=m_dark, parent=sq_arc, col=col)
        make_capsule(f'{p}sq_a2_{side}', 0.011, 0.062, loc=(0, 0, -0.015), rot=(0, math.pi / 2 + sx * 0.42, 0), mat=m_dark, parent=sq_arc, col=col)

        curved_arc = make_empty(f'{p}curved_arc_{side}', (sx * 0.118, -0.252, hz - 0.036), parent=head_sq, col=col)
        c_arc_main = make_torus_arc(
            f'{p}c_arc_main_{side}', major_r=0.054, minor_r=0.0235,
            arc_start=math.pi * 0.04, arc_end=math.pi * 0.96, major_seg=24,
            loc=(0, 0, 0), rot=(math.pi / 2, 0, 0),
            mat=m_dark, parent=curved_arc, col=col,
        )
        c_arc_main.scale = (1.0, 1.08, 0.56)
        for ang in (math.pi * 0.04, math.pi * 0.96):
            make_sphere(
                f'{p}c_cap_{side}_{ang:.2f}', 0.0235,
                scale=(1.0, 0.56, 1.08),
                loc=(0.054 * math.cos(ang), 0, 0.054 * math.sin(ang) * 1.08),
                mat=m_dark, parent=curved_arc, col=col,
            )

        huaji_eye = make_empty(f'{p}huaji_eye_{side}', (sx * 0.122, -0.252, hz - 0.024), parent=head_sq, col=col)
        _make_extruded_poly_y(
            f'{p}huaji_rim_{side}', _huaji_eye_pts(rx=0.072, rz_top=0.044, rz_bot=0.040, arch_bot=0.046, pad=0.0085),
            depth=0.016, bevel=0.003, loc=(0, 0.002, 0), mat=m_dark, parent=huaji_eye, col=col,
        )
        _make_extruded_poly_y(
            f'{p}huaji_sclera_{side}', _huaji_eye_pts(rx=0.072, rz_top=0.044, rz_bot=0.040, arch_bot=0.046, pad=0.0),
            depth=0.018, bevel=0.003, loc=(0, -0.002, 0), mat=m_eye_w, parent=huaji_eye, col=col,
        )
        huaji_pupil = make_empty(f'{p}huaji_pupil_{side}', (-0.036, -0.012, 0.008), parent=huaji_eye, col=col)
        m_jet = make_mat(f'{p}jet_pupil', '#05070B', roughness=0.32, coat=0.20)
        make_sphere(f'{p}huaji_iris_{side}', 0.031, scale=(0.98, 0.34, 1.04), mat=m_jet, parent=huaji_pupil, col=col)

        face['eyes'][side] = {
            'grp': eye_grp, 'sclera': sclera, 'pupil': pupil_piv, 'star': star,
            'sq_arc': sq_arc, 'curved_arc': curved_arc,
            'huaji_eye': huaji_eye, 'huaji_pupil': huaji_pupil,
        }
        brow = make_capsule(f'{p}brow_{side}', 0.016, 0.094, loc=(sx * 0.118, -0.260, hz + 0.078), rot=(0, math.pi / 2, 0), mat=m_hair, parent=head_sq, col=col)
        face['brows'][side] = brow
        blush = make_sphere(f'{p}blush_{side}', 0.032, scale=(1.25, 0.14, 0.58), loc=(sx * 0.168, -0.244, hz - 0.078), mat=m_blush, parent=head_sq, col=col)
        face['blush'][side] = blush

    # ===== MOUTHS (Original v4 + EP03 Deadpan / Chew / Serious Lock-In / Awe) =====
    mz = hz - 0.122

    # NEW 1: DEADPAN (`佛系/怀疑/平淡试吃`) — clean flat slightly-tilted minimal line
    m_deadpan = make_empty(f'{p}m_deadpan', (0.0, -0.255, mz + 0.004), parent=head_sq, col=col)
    make_capsule(f'{p}m_dp_line', 0.010, 0.082, loc=(0, 0, 0), rot=(0, math.pi / 2 + 0.05, 0), mat=m_dark, parent=m_deadpan, col=col)

    # NEW 2: CHEW_FULL (`鼓腮咀嚼`) — cute cheerful little munching smile curve (never looks like a frown!)
    m_chew = make_empty(f'{p}m_chew_full', (0.0, -0.256, mz + 0.008), parent=head_sq, col=col)
    make_torus_arc(
        f'{p}m_cw_arc', major_r=0.036, minor_r=0.010,
        arc_start=math.pi * 1.15, arc_end=math.pi * 1.85, major_seg=16,
        loc=(0, 0, 0.024), rot=(math.pi / 2, 0, 0), mat=m_dark, parent=m_chew, col=col,
    )

    # NEW 3: SERIOUS LOCK-IN (`1帧切认真脸 / 锁定战斗状态`) — sharp intense downturned frown
    m_serious = make_empty(f'{p}m_serious_lockin', (0.0, -0.256, mz - 0.004), parent=head_sq, col=col)
    make_torus_arc(
        f'{p}m_sr_arc', major_r=0.068, minor_r=0.012,
        arc_start=math.pi * 0.20, arc_end=math.pi * 0.80, major_seg=18,
        loc=(0, 0, -0.050), rot=(math.pi / 2, 0, 0), mat=m_dark, parent=m_serious, col=col,
    )

    # Original v4 expressive mouths
    m_evil = make_empty(f'{p}m_evil_smirk', (0.018, -0.252, mz + 0.006), rot=(0, -0.18, 0), parent=head_sq, col=col)
    make_rbox(f'{p}m_ev_bg', (0.148, 0.022, 0.056), bevel=0.024, loc=(0, 0, 0), mat=m_dark, parent=m_evil, col=col)
    make_rbox(f'{p}m_ev_th', (0.128, 0.025, 0.034), bevel=0.014, loc=(0.004, -0.004, 0.004), mat=m_white, parent=m_evil, col=col)
    for tx in (-0.032, 0.008, 0.044):
        make_rbox(f'{p}m_ev_ln_{tx}', (0.005, 0.012, 0.032), bevel=0.001, loc=(tx, -0.016, 0.004), mat=m_dark, parent=m_evil, col=col)

    m_happy = make_empty(f'{p}m_happy', (0, -0.250, mz - 0.002), parent=head_sq, col=col)
    make_rbox(f'{p}m_hap_c', (0.128, 0.024, 0.074), bevel=0.028, mat=m_mouth_in, parent=m_happy, col=col)
    make_rbox(f'{p}m_hap_t', (0.098, 0.020, 0.018), bevel=0.006, loc=(0, -0.005, 0.024), mat=m_white, parent=m_happy, col=col)
    make_sphere(f'{p}m_hap_tg', 0.028, scale=(1.2, 0.5, 0.6), loc=(0, -0.006, -0.018), mat=m_tongue, parent=m_happy, col=col)

    m_uhoh = make_empty(f'{p}m_uhoh', (0, -0.250, mz - 0.004), parent=head_sq, col=col)
    make_rbox(f'{p}m_uh_c', (0.068, 0.026, 0.078), bevel=0.028, mat=m_mouth_in, parent=m_uhoh, col=col)

    m_grit = make_empty(f'{p}m_grit', (0, -0.251, mz - 0.002), parent=head_sq, col=col)
    make_rbox(f'{p}m_gr_bg', (0.145, 0.024, 0.056), bevel=0.016, mat=m_dark, parent=m_grit, col=col)
    make_rbox(f'{p}m_gr_th', (0.124, 0.026, 0.038), bevel=0.010, loc=(0, -0.004, 0), mat=m_white, parent=m_grit, col=col)

    m_scream = make_empty(f'{p}m_scream', (0, -0.250, mz - 0.018), parent=head_sq, col=col)
    make_rbox(f'{p}m_sc_cav', (0.178, 0.032, 0.136), bevel=0.044, mat=m_mouth_in, parent=m_scream, col=col)
    make_rbox(f'{p}m_sc_tup', (0.134, 0.026, 0.024), bevel=0.008, loc=(0, -0.006, 0.046), mat=m_white, parent=m_scream, col=col)
    make_rbox(f'{p}m_sc_tdn', (0.120, 0.024, 0.020), bevel=0.007, loc=(0, -0.006, -0.048), mat=m_white, parent=m_scream, col=col)
    make_sphere(f'{p}m_sc_tng', 0.044, scale=(1.25, 0.52, 0.72), loc=(0, -0.008, -0.022), mat=m_tongue, parent=m_scream, col=col)

    m_tri = make_empty(f'{p}m_giggle_tri', (0.0, -0.252, mz + 0.008), parent=head_sq, col=col)
    _make_tri_prism(f'{p}m_tri_rim', width=0.098, height=0.088, depth=0.022, bevel=0.009, loc=(0, 0.002, 0), mat=m_dark, parent=m_tri, col=col)
    _make_tri_prism(f'{p}m_tri_cav', width=0.078, height=0.068, depth=0.024, bevel=0.007, loc=(0, -0.003, 0.001), mat=m_mouth_in, parent=m_tri, col=col)
    make_rbox(f'{p}m_tri_tooth', (0.054, 0.018, 0.014), bevel=0.004, loc=(0, -0.010, 0.021), mat=m_white, parent=m_tri, col=col)
    make_sphere(f'{p}m_tri_tng', 0.020, scale=(1.05, 0.50, 0.72), loc=(0, -0.010, -0.014), mat=m_tongue, parent=m_tri, col=col)

    m_cgrin = make_empty(f'{p}m_cheeky_grin', (0.0, -0.2585, mz + 0.008), parent=head_sq, col=col)
    grin_tex = Path(__file__).resolve().parent.parent / 'textures' / 'cheeky_grin.png'
    _make_curved_decal_y(
        f'{p}m_cg_decal', grin_tex,
        width=0.188, height=0.094, curve_x=0.004, curve_z=0.002,
        loc=(0.0, 0.0, 0.0), parent=m_cgrin, col=col,
    )

    face['mouths'] = {
        'deadpan': m_deadpan,
        'chew_full': m_chew,
        'serious_lockin': m_serious,
        'evil_smirk': m_evil,
        'cheeky_grin': m_cgrin,
        'giggle_tri': m_tri,
        'happy_open': m_happy,
        'uhoh_o': m_uhoh,
        'grit_teeth': m_grit,
        'scream_huge': m_scream,
    }

    sw_L = make_cylinder(f'{p}sweat_L', 0.028, 0.003, 0.092, loc=(0.225, -0.195, hz + 0.065), rot=(0, -0.22, 0), mat=m_sweat, parent=head_sq, col=col)
    sw_R = make_cylinder(f'{p}sweat_R', 0.026, 0.003, 0.088, loc=(-0.228, -0.195, hz + 0.055), rot=(0, 0.24, 0), mat=m_sweat, parent=head_sq, col=col)
    face['fx'] = {'sweat_L': sw_L, 'sweat_R': sw_R}

    rig = {
        'root': root, 'pelvis': pelvis, 'torso': torso, 'chest': chest,
        'neck': neck, 'head': head, 'head_squash': head_sq,
        'hair_grp': hair_grp, 'brain_heat': brain_heat,
        'arms': arms, 'legs': legs, 'face': face,
    }
    return rig


def set_brain_heat(rig, frame, val=0.0):
    rig['brain_heat'].outputs[0].default_value = val
    rig['brain_heat'].outputs[0].keyframe_insert('default_value', frame=frame)


def set_face_ep03(
    rig,
    frame,
    mouth='deadpan',
    mouth_scale=(1.0, 1.0, 1.0),
    eye_scale=1.0,
    eye_squint_z=1.0,
    pupil_scale=1.0,
    gaze=(0.0, 0.0),
    star_eyes=False,
    squeeze_eyes=False,
    curved_eyes=False,
    huaji_eyes=False,
    brow_L=(0.0, 0.0),
    brow_R=(0.0, 0.0),
    show_brows=True,
    head_squash=(1.0, 1.0, 1.0),
    cheek_puff=0.0,
    sweat=0,
    blush_scale=1.0,
):
    hz = 0.235
    face = rig['face']
    key_transform(rig['head_squash'], frame, scale=head_squash)

    show_open = (not squeeze_eyes) and (not curved_eyes) and (not huaji_eyes)
    for side, sx in (('L', 1), ('R', -1)):
        e = face['eyes'][side]
        _vis_rec(e['grp'], show_open, frame)
        _vis_rec(e['sq_arc'], squeeze_eyes, frame)
        _vis_rec(e['curved_arc'], curved_eyes, frame)
        _vis_rec(e['huaji_eye'], huaji_eyes, frame)
        _vis_rec(e['star'], show_open and star_eyes, frame)
        key_transform(e['grp'], frame, scale=(eye_scale, 1.0, eye_scale * eye_squint_z))
        key_transform(e['curved_arc'], frame, scale=(eye_scale, 1.0, eye_scale * eye_squint_z))
        key_transform(e['huaji_eye'], frame, scale=(eye_scale, 1.0, eye_scale * eye_squint_z))
        key_transform(e['pupil'], frame, loc=(gaze[0], -0.014, -0.002 + gaze[1]), scale=(pupil_scale, 1.0, pupil_scale))
        key_transform(e['huaji_pupil'], frame, loc=(gaze[0], -0.012, 0.002 + gaze[1]), scale=(pupil_scale, 1.0, pupil_scale))

        bdz, btilt = brow_L if side == 'L' else brow_R
        _vis_rec(face['brows'][side], show_brows, frame)
        key_transform(face['brows'][side], frame, loc=(sx * 0.118, -0.260, hz + 0.078 + bdz), rot=(0, math.pi / 2 + btilt, 0))
        key_transform(face['blush'][side], frame, scale=(blush_scale, 1.0, blush_scale))

        ck = face['cheeks'][side]
        _vis_rec(ck, cheek_puff > 0.02, frame)
        s_ck = max(0.01, cheek_puff)
        key_transform(ck, frame, scale=(s_ck, s_ck, s_ck))

    for mname, mobj in face['mouths'].items():
        _vis_rec(mobj, mname == mouth, frame)
        if mname == mouth:
            key_transform(mobj, frame, scale=mouth_scale)

    _vis_rec(face['fx']['sweat_R'], sweat >= 1, frame)
    _vis_rec(face['fx']['sweat_L'], sweat >= 2, frame)


def apply_body_pose(rig, pose_dict, frame):
    if 'pelvis_loc' in pose_dict:
        key_transform(rig['pelvis'], frame, loc=pose_dict['pelvis_loc'])
    for jname in ('pelvis', 'torso', 'chest', 'neck', 'head'):
        if jname in pose_dict:
            r = pose_dict[jname]
            key_transform(rig[jname], frame, rot=tuple(math.radians(a) for a in r))
    for side in ('L', 'R'):
        for part in ('shoulder', 'elbow', 'hand', 'thumb'):
            k = f'{part}_{side}'
            if k in pose_dict:
                r = pose_dict[k]
                key_transform(rig['arms'][side][part], frame, rot=tuple(math.radians(a) for a in r))
        for part in ('hip', 'knee', 'foot'):
            k = f'{part}_{side}'
            if k in pose_dict:
                r = pose_dict[k]
                key_transform(rig['legs'][side][part], frame, rot=tuple(math.radians(a) for a in r))


build_xiaojiu_ep03 = create_xiaojiu_ep03
