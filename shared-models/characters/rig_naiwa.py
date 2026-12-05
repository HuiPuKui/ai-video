"""Turnaround-Accurate Pixar Clay 3D '奶蛙' Rig (Clean v7 Restoration — Beloved Smooth Chubby Pop-Mart Style!).

Features:
- Smooth Subsurf pear/teardrop body-head in velvety milk-yellow (`#F4CA54`) with soft pale cream oval belly (`#FFF3C4`).
- Seamless Catmull-Rom curved clay arms with smooth UV yellow -> olive-khaki wrist gradient + cute olive stubby fingers
  gripping the pinched ends of a fluffy white terry-cloth diagonal bath towel across its back!
- Wide-set tapered yellow -> olive-khaki legs & splayed 3-toed webbed olive feet.
- Flush spherical sage-lime green irises (`#69BE4B`) + independently rotating HUGE glossy black pupils for the iconic
  deadpan side-eye stare (`斜眼死亡凝视`) + cute subtle frog lip & flat horizontal mouth slit (`—`).
- Cute white bath-foam swirl on top of head + fluffy white soap-foam puffs on its chubby lower rear/butt!
"""
import math
import bpy
import bmesh
from mathutils import Vector

from b_utils import (
    make_mat, make_empty, make_sphere, make_capsule, link_obj,
)


def _srgb_to_lin(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _hex_lin(h):
    h = h.lstrip('#')
    return tuple(_srgb_to_lin(int(h[i:i + 2], 16) / 255.0) for i in (0, 2, 4))


def _add_subsurf(obj, levels=1, render_levels=2):
    m = obj.modifiers.new('Subsurf', 'SUBSURF')
    m.levels = levels
    m.render_levels = render_levels
    for p in obj.data.polygons:
        p.use_smooth = True


def _make_naiwa_body_mat(name):
    """Smooth pear-body shader: warm velvety milk-yellow (`#F4CA54`) + soft pale cream oval belly (`#FFF3C4`) on front `-Y`."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    bsdf = nt.nodes.new('ShaderNodeBsdfPrincipled')

    tc = nt.nodes.new('ShaderNodeTexCoord')
    sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(tc.outputs['Object'], sep.inputs['Vector'])

    # Belly center: (0, -0.35, 0.62), oval rx=0.25, rz=0.28, front only (`Y < -0.10`)
    mx = nt.nodes.new('ShaderNodeMath'); mx.operation = 'DIVIDE'; mx.inputs[1].default_value = 0.26
    nt.links.new(sep.outputs['X'], mx.inputs[0])
    mx2 = nt.nodes.new('ShaderNodeMath'); mx2.operation = 'MULTIPLY'
    nt.links.new(mx.outputs['Value'], mx2.inputs[0]); nt.links.new(mx.outputs['Value'], mx2.inputs[1])

    sz = nt.nodes.new('ShaderNodeMath'); sz.operation = 'SUBTRACT'; sz.inputs[1].default_value = 0.61
    nt.links.new(sep.outputs['Z'], sz.inputs[0])
    dz = nt.nodes.new('ShaderNodeMath'); dz.operation = 'DIVIDE'; dz.inputs[1].default_value = 0.28
    nt.links.new(sz.outputs['Value'], dz.inputs[0])
    dz2 = nt.nodes.new('ShaderNodeMath'); dz2.operation = 'MULTIPLY'
    nt.links.new(dz.outputs['Value'], dz2.inputs[0]); nt.links.new(dz.outputs['Value'], dz2.inputs[1])

    r2 = nt.nodes.new('ShaderNodeMath'); r2.operation = 'ADD'
    nt.links.new(mx2.outputs['Value'], r2.inputs[0]); nt.links.new(dz2.outputs['Value'], r2.inputs[1])

    belly_ramp = nt.nodes.new('ShaderNodeMapRange')
    belly_ramp.inputs['From Min'].default_value = 0.72
    belly_ramp.inputs['From Max'].default_value = 1.06
    belly_ramp.inputs['To Min'].default_value = 1.0
    belly_ramp.inputs['To Max'].default_value = 0.0
    belly_ramp.clamp = True
    nt.links.new(r2.outputs['Value'], belly_ramp.inputs['Value'])

    front_mask = nt.nodes.new('ShaderNodeMapRange')
    front_mask.inputs['From Min'].default_value = -0.22
    front_mask.inputs['From Max'].default_value = -0.05
    front_mask.inputs['To Min'].default_value = 1.0
    front_mask.inputs['To Max'].default_value = 0.0
    front_mask.clamp = True
    nt.links.new(sep.outputs['Y'], front_mask.inputs['Value'])

    fac = nt.nodes.new('ShaderNodeMath'); fac.operation = 'MULTIPLY'
    nt.links.new(belly_ramp.outputs['Result'], fac.inputs[0])
    nt.links.new(front_mask.outputs['Result'], fac.inputs[1])

    mix = nt.nodes.new('ShaderNodeMix')
    mix.data_type = 'RGBA'
    mix.inputs['A'].default_value = (*_hex_lin('#F4CA54'), 1.0)
    mix.inputs['B'].default_value = (*_hex_lin('#FFF3C4'), 1.0)
    nt.links.new(fac.outputs['Value'], mix.inputs['Factor'])
    nt.links.new(mix.outputs['Result'], bsdf.inputs['Base Color'])

    bsdf.inputs['Roughness'].default_value = 0.44
    if 'Subsurface Weight' in bsdf.inputs:
        bsdf.inputs['Subsurface Weight'].default_value = 0.18
    if 'Subsurface Scale' in bsdf.inputs:
        bsdf.inputs['Subsurface Scale'].default_value = 0.02
    if 'Coat Weight' in bsdf.inputs:
        bsdf.inputs['Coat Weight'].default_value = 0.06
    nt.links.new(bsdf.outputs['BSDF'], out.inputs['Surface'])
    return mat


def _make_uv_gradient_mat(name, u_yellow_end=0.72, u_olive_start=0.92):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    bsdf = nt.nodes.new('ShaderNodeBsdfPrincipled')
    tc = nt.nodes.new('ShaderNodeTexCoord')
    sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    ramp = nt.nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.interpolation = 'B_SPLINE'
    ramp.color_ramp.elements[0].position = u_yellow_end
    ramp.color_ramp.elements[0].color = (*_hex_lin('#F4CA54'), 1.0)
    ramp.color_ramp.elements[1].position = u_olive_start
    ramp.color_ramp.elements[1].color = (*_hex_lin('#5E5C32'), 1.0)
    nt.links.new(tc.outputs['UV'], sep.inputs['Vector'])
    nt.links.new(sep.outputs['Y'], ramp.inputs['Fac'])
    nt.links.new(ramp.outputs['Color'], bsdf.inputs['Base Color'])
    bsdf.inputs['Roughness'].default_value = 0.44
    if 'Subsurface Weight' in bsdf.inputs:
        bsdf.inputs['Subsurface Weight'].default_value = 0.16
    nt.links.new(bsdf.outputs['BSDF'], out.inputs['Surface'])
    return mat


def _make_leg_gradient_mat(name, z_olive_end=-0.39, z_yellow_start=-0.22):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    bsdf = nt.nodes.new('ShaderNodeBsdfPrincipled')
    tc = nt.nodes.new('ShaderNodeTexCoord')
    sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    mr = nt.nodes.new('ShaderNodeMapRange')
    mr.inputs['From Min'].default_value = z_olive_end
    mr.inputs['From Max'].default_value = z_yellow_start
    mr.inputs['To Min'].default_value = 0.0
    mr.inputs['To Max'].default_value = 1.0
    mr.clamp = True
    mix = nt.nodes.new('ShaderNodeMix')
    mix.data_type = 'RGBA'
    mix.inputs['A'].default_value = (*_hex_lin('#5E5C32'), 1.0)
    mix.inputs['B'].default_value = (*_hex_lin('#F4CA54'), 1.0)
    nt.links.new(tc.outputs['Object'], sep.inputs['Vector'])
    nt.links.new(sep.outputs['Z'], mr.inputs['Value'])
    nt.links.new(mr.outputs['Result'], mix.inputs['Factor'])
    nt.links.new(mix.outputs['Result'], bsdf.inputs['Base Color'])
    bsdf.inputs['Roughness'].default_value = 0.44
    if 'Subsurface Weight' in bsdf.inputs:
        bsdf.inputs['Subsurface Weight'].default_value = 0.16
    nt.links.new(bsdf.outputs['BSDF'], out.inputs['Surface'])
    return mat


def _make_towel_mat(name):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get('Principled BSDF')
    tc = nt.nodes.new('ShaderNodeTexCoord')
    n1 = nt.nodes.new('ShaderNodeTexNoise')
    n1.inputs['Scale'].default_value = 95.0
    n1.inputs['Detail'].default_value = 6.0
    bump = nt.nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = 0.24
    bump.inputs['Distance'].default_value = 0.004
    nt.links.new(tc.outputs['Object'], n1.inputs['Vector'])
    nt.links.new(n1.outputs['Fac'], bump.inputs['Height'])
    nt.links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])
    bsdf.inputs['Base Color'].default_value = (0.95, 0.96, 0.98, 1.0)
    bsdf.inputs['Roughness'].default_value = 0.92
    if 'Sheen Weight' in bsdf.inputs:
        bsdf.inputs['Sheen Weight'].default_value = 0.65
    return mat


def _build_smooth_arm_tube(name, ctrl_pts, rads, mat, parent, col):
    def _eval_chain(steps_per_seg=7):
        n = len(ctrl_pts)
        out_p, out_r, out_v = [], [], []
        total = (n - 1) * steps_per_seg
        for i in range(n - 1):
            p0 = Vector(ctrl_pts[max(0, i - 1)])
            p1 = Vector(ctrl_pts[i])
            p2 = Vector(ctrl_pts[i + 1])
            p3 = Vector(ctrl_pts[min(n - 1, i + 2)])
            r1, r2 = rads[i], rads[i + 1]
            cnt = steps_per_seg + (1 if i == n - 2 else 0)
            for s in range(cnt):
                t = s / steps_per_seg
                t2, t3 = t * t, t * t * t
                pos = 0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 + (-p0 + 3 * p1 - 3 * p2 + p3) * t3)
                out_p.append(pos)
                out_r.append(r1 + (r2 - r1) * t)
                out_v.append((i * steps_per_seg + s) / max(1, total))
        return out_p, out_r, out_v

    c_pts, c_rads, c_vs = _eval_chain(7)
    n_seg = 16
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new('UVMap')
    rings = []
    prev_n = Vector((0, 0, 1))
    for k, (pt, rad) in enumerate(zip(c_pts, c_rads)):
        tan = (c_pts[1] - c_pts[0]).normalized() if k == 0 else ((c_pts[-1] - c_pts[-2]).normalized() if k == len(c_pts) - 1 else (c_pts[k + 1] - c_pts[k - 1]).normalized())
        ref = prev_n - tan * prev_n.dot(tan)
        if ref.length < 1e-4:
            ref = Vector((1, 0, 0)) - tan * tan.x
        nrm = ref.normalized()
        binrm = tan.cross(nrm).normalized()
        prev_n = nrm
        row = [bm.verts.new(pt + (nrm * math.cos(i * math.tau / n_seg) + binrm * math.sin(i * math.tau / n_seg)) * rad) for i in range(n_seg)]
        rings.append((row, c_vs[k]))
    for r in range(len(rings) - 1):
        r0, v0 = rings[r]
        r1, v1 = rings[r + 1]
        for i in range(n_seg):
            ni = (i + 1) % n_seg
            f = bm.faces.new((r0[i], r0[ni], r1[ni], r1[i]))
            for loop, uv in zip(f.loops, ((i / n_seg, v0), ((i + 1) / n_seg, v0), ((i + 1) / n_seg, v1), (i / n_seg, v1))):
                loop[uv_layer].uv = uv
    bm.faces.new(list(reversed(rings[0][0])))
    bm.faces.new(rings[-1][0])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.data.materials.append(mat)
    _add_subsurf(obj, 2, 2)
    link_obj(obj, col)
    obj.parent = parent
    return obj


def _build_pear_torso_mesh(name, mat, parent, col):
    rings = [
        (0.32, 0.04, 0.04, 0.04,  0.00),
        (0.35, 0.18, 0.16, 0.16,  0.00),
        (0.42, 0.33, 0.30, 0.28, -0.01),
        (0.52, 0.42, 0.39, 0.34, -0.02),
        (0.64, 0.45, 0.42, 0.35, -0.02),
        (0.76, 0.43, 0.38, 0.33, -0.01),
        (0.88, 0.38, 0.31, 0.29,  0.00),
        (0.99, 0.30, 0.23, 0.24,  0.01),
        (1.09, 0.22, 0.19, 0.20,  0.01),
        (1.18, 0.185, 0.175, 0.18, 0.00),
        (1.27, 0.168, 0.165, 0.17, 0.00),
        (1.34, 0.145, 0.145, 0.15, 0.00),
        (1.39, 0.095, 0.095, 0.10, 0.00),
        (1.42, 0.035, 0.035, 0.035, 0.00),
    ]
    n_seg = 28
    bm = bmesh.new()
    ring_verts = []
    for z, rx, ry_f, ry_b, yc in rings:
        row = []
        for i in range(n_seg):
            a = (i / n_seg) * math.tau
            ca, sa = math.cos(a), math.sin(a)
            x = rx * ca
            ry = ry_f if sa < 0 else ry_b
            y = yc + ry * sa
            row.append(bm.verts.new((x, y, z)))
        ring_verts.append(row)
    for r in range(len(ring_verts) - 1):
        r0, r1 = ring_verts[r], ring_verts[r + 1]
        for i in range(n_seg):
            ni = (i + 1) % n_seg
            bm.faces.new((r0[i], r0[ni], r1[ni], r1[i]))
    bm.faces.new(list(reversed(ring_verts[0])))
    bm.faces.new(ring_verts[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.data.materials.append(mat)
    _add_subsurf(obj, 2, 3)
    link_obj(obj, col)
    obj.parent = parent
    return obj


def _build_tapered_leg_and_webbed_foot(name, side_sx, m_leg, m_olive, parent, col):
    hip = make_empty(f'{name}_hip', (side_sx * 0.21, 0.0, 0.44), parent=parent, col=col)
    bm = bmesh.new()
    prof = [
        (0.02, 0.135, 0.145),
        (-0.08, 0.125, 0.130),
        (-0.20, 0.090, 0.095),
        (-0.31, 0.056, 0.060),
        (-0.38, 0.038, 0.042),
        (-0.42, 0.045, 0.052),
    ]
    n_s = 18
    rows = []
    for z, rx, ry in prof:
        row = [bm.verts.new((rx * math.cos(i * math.tau / n_s), ry * math.sin(i * math.tau / n_s), z)) for i in range(n_s)]
        rows.append(row)
    for r in range(len(rows) - 1):
        for i in range(n_s):
            ni = (i + 1) % n_s
            bm.faces.new((rows[r][i], rows[r][ni], rows[r + 1][ni], rows[r + 1][i]))
    bm.faces.new(list(reversed(rows[0])))
    bm.faces.new(rows[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(f'{name}_leg_m')
    bm.to_mesh(mesh)
    bm.free()
    leg_obj = bpy.data.objects.new(f'{name}_leg', mesh)
    leg_obj.data.materials.append(m_leg)
    _add_subsurf(leg_obj, 2, 2)
    link_obj(leg_obj, col)
    leg_obj.parent = hip

    foot = make_empty(f'{name}_foot', (0.0, 0.0, -0.42), rot=(0.0, 0.0, math.radians(-side_sx * 18.0)), parent=hip, col=col)
    make_sphere(f'{name}_heel', 0.056, scale=(1.15, 1.35, 0.42), loc=(0.0, 0.02, 0.018), mat=m_olive, parent=foot, col=col)
    for ti, (ang_deg, tlen) in enumerate(((-28.0, 0.175), (0.0, 0.215), (28.0, 0.165))):
        ang = math.radians(ang_deg)
        tx = math.sin(ang) * (tlen * 0.55)
        ty = -math.cos(ang) * (tlen * 0.55)
        make_capsule(f'{name}_toe_{ti}', 0.022, tlen, loc=(tx, ty, 0.016), rot=(math.pi / 2, 0.0, ang), mat=m_olive, parent=foot, col=col)
    make_sphere(f'{name}_web', 0.088, scale=(1.25, 1.10, 0.20), loc=(0.0, -0.075, 0.012), mat=m_olive, parent=foot, col=col)
    return hip


def _build_gathered_bath_towel(name, mat, parent, col):
    nu, nv = 28, 10
    bm = bmesh.new()
    grid = []
    p_lo = Vector((0.46, 0.25, 0.53))
    p_hi = Vector((-0.44, 0.26, 1.11))
    axis = (p_hi - p_lo).normalized()
    width_dir = Vector((0, 1, 0)).cross(axis).normalized()
    back_dir = axis.cross(width_dir).normalized()
    if back_dir.y < 0:
        back_dir = -back_dir

    for iv in range(nv + 1):
        vn = (iv / nv - 0.5) * 2.0
        row = []
        for iu in range(nu + 1):
            u = iu / nu
            un = (u - 0.5) * 2.0
            base = p_lo.lerp(p_hi, u)
            pinch_lo = 1.0 - 0.62 * math.exp(-((u - 0.14) / 0.08) ** 2)
            pinch_hi = 1.0 - 0.62 * math.exp(-((u - 0.86) / 0.08) ** 2)
            half_w = 0.095 * pinch_lo * pinch_hi * (1.0 - 0.15 * un * un)
            bulge_y = 0.115 * (1.0 - un * un) - 0.04 * (un ** 4)
            fold = 0.014 * math.sin(vn * 5.0 + un * 4.0) * (1.0 - 0.4 * abs(un))
            pos = base + width_dir * (vn * half_w) + back_dir * (bulge_y + fold)
            row.append(bm.verts.new(pos))
        grid.append(row)

    for iv in range(nv):
        for iu in range(nu):
            bm.faces.new((grid[iv][iu], grid[iv][iu + 1], grid[iv + 1][iu + 1], grid[iv + 1][iu]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    obj.data.materials.append(mat)
    sol = obj.modifiers.new('Solidify', 'SOLIDIFY')
    sol.thickness = 0.024
    sol.offset = 0.0
    _add_subsurf(obj, 1, 2)
    link_obj(obj, col)
    obj.parent = parent
    return obj


def _make_foam_cluster(name, puffs, mat, parent, col):
    grp = make_empty(name, (0, 0, 0), parent=parent, col=col)
    for i, (px, py, pz, r) in enumerate(puffs):
        s = make_sphere(f'{name}_{i}', r, scale=(1.08, 1.0, 0.92), loc=(px, py, pz), mat=mat, parent=grp, col=col)
        s.visible_shadow = False
    return grp


def create_naiwa_rig(name='Naiwa', loc=(0.0, 0.0, 0.0), rot=(0.0, 0.0, 0.0), col=None):
    """Build beloved Pixar clay 3D '奶蛙' v7 with iconic spherical sage-green side-eye pupils,
    smooth curved clay arms gripping the gathered diagonal towel, head foam & butt foam puffs!"""
    p = name + '_'
    root = make_empty(f'{p}root', loc, rot=rot, col=col)
    body_piv = make_empty(f'{p}body_piv', (0.0, 0.0, 0.0), parent=root, col=col)

    m_body = _make_naiwa_body_mat(f'{p}body_m')
    m_arm_grad = _make_uv_gradient_mat(f'{p}arm_grad', u_yellow_end=0.72, u_olive_start=0.92)
    m_leg_grad = _make_leg_gradient_mat(f'{p}leg_grad', z_olive_end=-0.39, z_yellow_start=-0.22)
    m_olive = make_mat(f'{p}olive_m', '#5E5C32', roughness=0.52)
    m_eye_ring = make_mat(f'{p}eye_ring', '#69BE4B', roughness=0.25, coat=0.42)
    m_pupil = make_mat(f'{p}pupil', '#060608', roughness=0.04, coat=1.0)
    m_spec = make_mat(f'{p}spec', '#FFFFFF', roughness=0.05, emission='#FFFFFF', emission_strength=2.2)
    m_lip = make_mat(f'{p}lip', '#E8BD52', roughness=0.45, sss=0.18)
    m_mouth_line = make_mat(f'{p}m_line', '#261408', roughness=0.38)
    m_foam = make_mat(f'{p}foam', '#FFFFFF', roughness=0.36, sss=0.25, emission='#F8FAFC', emission_strength=0.20)
    m_towel = _make_towel_mat(f'{p}towel')

    # 1. Exact smooth pear-shaped body-head mesh
    _build_pear_torso_mesh(f'{p}body_mesh', m_body, body_piv, col)

    # 2. Iconic '奶蛙' Side-Eye Face (`naiwa_sideeye_ref.jpg` 1:1 faithful!)
    face_piv = make_empty(f'{p}face_piv', (0.0, 0.0, 1.25), parent=body_piv, col=col)
    pupils = {}
    for side, sx in (('L', 1), ('R', -1)):
        eg = make_empty(f'{p}eye_{side}', (sx * 0.088, -0.126, 0.022), rot=(0.0, 0.0, math.radians(-sx * 22.0)), parent=face_piv, col=col)
        make_sphere(f'{p}ering_{side}', 0.054, scale=(1.0, 1.0, 1.0), loc=(0.0, 0.0, 0.0), mat=m_eye_ring, parent=eg, col=col)
        pp = make_empty(f'{p}pup_piv_{side}', (0.0, 0.0, 0.0), parent=eg, col=col)
        make_sphere(f'{p}epup_{side}', 0.035, scale=(1.0, 0.78, 1.0), loc=(0.0, -0.032, 0.0), mat=m_pupil, parent=pp, col=col)
        make_sphere(f'{p}ehi_{side}', 0.008, loc=(-0.011, -0.056, 0.012), mat=m_spec, parent=pp, col=col)
        pupils[side] = pp

    make_sphere(f'{p}lip_up', 0.048, scale=(1.12, 0.78, 0.30), loc=(0.0, -0.146, -0.038), mat=m_lip, parent=face_piv, col=col)
    make_sphere(f'{p}lip_lo', 0.042, scale=(1.02, 0.72, 0.28), loc=(0.0, -0.143, -0.052), mat=m_lip, parent=face_piv, col=col)
    m_calm = make_capsule(f'{p}mouth_calm', 0.0045, 0.068, loc=(0.0, -0.178, -0.046), rot=(0.0, math.pi / 2, 0.0), mat=m_mouth_line, parent=face_piv, col=col)
    m_shock = make_capsule(f'{p}mouth_shock', 0.0052, 0.080, loc=(0.0, -0.180, -0.046), rot=(0.0, math.pi / 2, 0.0), mat=m_mouth_line, parent=face_piv, col=col)

    # 3. Wide-set tapered frog legs + flat splayed 3-toed webbed olive feet
    leg_L = _build_tapered_leg_and_webbed_foot(f'{p}legL', 1, m_leg_grad, m_olive, body_piv, col)
    leg_R = _build_tapered_leg_and_webbed_foot(f'{p}legR', -1, m_leg_grad, m_olive, body_piv, col)

    # 4. Seamless Curved Clay Arms + Gathered White Bath Towel
    scrub_grp = make_empty(f'{p}scrub_grp', (0.0, 0.0, 0.0), parent=body_piv, col=col)

    r_pts = [
        (-0.27,  0.04, 0.87),
        (-0.46,  0.09, 0.81),
        (-0.56,  0.17, 0.89),
        (-0.49,  0.24, 1.01),
        (-0.33,  0.28, 1.07),
    ]
    r_rads = [0.105, 0.090, 0.082, 0.068, 0.052]
    _build_smooth_arm_tube(f'{p}armR', r_pts, r_rads, m_arm_grad, scrub_grp, col)
    for fi, (ox, oy, oz) in enumerate(((-0.29, 0.29, 1.10), (-0.27, 0.30, 1.07), (-0.28, 0.30, 1.03))):
        make_sphere(f'{p}fingR_{fi}', 0.020, scale=(1.2, 0.9, 0.85), loc=(ox, oy, oz), mat=m_olive, parent=scrub_grp, col=col)

    l_pts = [
        (0.27,  0.04, 0.86),
        (0.49,  0.08, 0.78),
        (0.57,  0.15, 0.65),
        (0.50,  0.23, 0.56),
        (0.37,  0.27, 0.56),
    ]
    l_rads = [0.105, 0.090, 0.082, 0.068, 0.052]
    _build_smooth_arm_tube(f'{p}armL', l_pts, l_rads, m_arm_grad, scrub_grp, col)
    for fi, (ox, oy, oz) in enumerate(((0.35, 0.29, 0.58), (0.33, 0.29, 0.55), (0.35, 0.28, 0.52))):
        make_sphere(f'{p}fingL_{fi}', 0.020, scale=(1.2, 0.9, 0.85), loc=(ox, oy, oz), mat=m_olive, parent=scrub_grp, col=col)

    towel = _build_gathered_bath_towel(f'{p}towel', m_towel, scrub_grp, col)

    # 5. Cute white bath foam crown on top of head
    head_foam = _make_foam_cluster(f'{p}head_foam', [
        (0.0, 0.0, 1.435, 0.072),
        (-0.055, -0.015, 1.415, 0.052),
        (0.058, 0.010, 1.412, 0.050),
        (0.015, 0.045, 1.418, 0.048),
        (-0.020, -0.042, 1.422, 0.044),
        (0.010, 0.0, 1.482, 0.046),
    ], m_foam, body_piv, col)

    # 6. Cute fluffy white soap-foam puffs on its chubby lower rear/butt
    rear_foam = _make_foam_cluster(f'{p}rear_foam', [
        (0.10,  0.34, 0.50, 0.062),
        (0.16,  0.32, 0.47, 0.048),
        (0.04,  0.35, 0.46, 0.044),
        (-0.14, 0.33, 0.53, 0.058),
        (-0.20, 0.30, 0.50, 0.046),
        (-0.09, 0.34, 0.57, 0.040),
    ], m_foam, body_piv, col)

    return {
        'root': root,
        'body_piv': body_piv,
        'face_piv': face_piv,
        'pupils': pupils,
        'mouth_calm': m_calm,
        'mouth_shock': m_shock,
        'scrub_grp': scrub_grp,
        'towel': towel,
        'legs': {'L': leg_L, 'R': leg_R},
        'head_foam': head_foam,
        'rear_foam': rear_foam,
    }
