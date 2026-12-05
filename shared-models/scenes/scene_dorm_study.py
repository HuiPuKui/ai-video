"""Modular Pixar / Blind-Box Studio College Dorm Study Scene for EP03 《记忆面包》.
Engineered for:
- Shot 01: Warm cozy midnight desk study, pressing Memory Bread onto 《高等数学》, first bite & realization
- Shot 02: True Hitchcock Dolly Zoom (front -Y completely open to y=-6.5m, rich layered back wall & side trim!)
- Shots 03-05: Book mountains, extra Memory Bread plate, iced cola can, and 41.5°C overheat showcase!
"""
import math
import random
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import bpy
import bmesh
from mathutils import Vector

from b_utils import (
    clear_scene,
    ensure_collection,
    link_obj,
    set_smooth,
    hex_to_rgba,
    make_mat,
    make_empty,
    make_rbox,
    make_sphere,
    make_capsule,
    make_cylinder,
    make_torus_arc,
    configure_eevee_studio,
    set_world_bg,
    add_light,
    aim_object_at,
)
from rig_xiaojiu_ep03 import create_xiaojiu_ep03, apply_body_pose, set_face_ep03

TEX_DIR = Path(__file__).resolve().parent.parent / 'textures'


def make_image_mat(name, tex_filename, roughness=0.42, emission_strength=0.0, alpha_blend=False, coat=0.0):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name)
    nt = mat.node_tree
    nodes, links = nt.nodes, nt.links
    bsdf = nodes.get('Principled BSDF')

    tex = nodes.new('ShaderNodeTexImage')
    img_path = TEX_DIR / tex_filename
    img = bpy.data.images.load(str(img_path), check_existing=True)
    try:
        img.pack()
    except Exception:
        pass
    tex.image = img
    tex.extension = 'EXTEND'

    links.new(tex.outputs['Color'], bsdf.inputs['Base Color'])
    bsdf.inputs['Roughness'].default_value = roughness
    if coat > 0.0 and 'Coat Weight' in bsdf.inputs:
        bsdf.inputs['Coat Weight'].default_value = coat
    if emission_strength > 0.0:
        links.new(tex.outputs['Color'], bsdf.inputs['Emission Color'])
        bsdf.inputs['Emission Strength'].default_value = emission_strength
    if alpha_blend:
        links.new(tex.outputs['Alpha'], bsdf.inputs['Alpha'])
        if hasattr(mat, 'surface_render_method'):
            mat.surface_render_method = 'BLENDED'
    return mat


def make_wood_mat(name='WarmOakWood', col_a='#C99663', col_b='#A57242', roughness=0.46):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name)
    nt = mat.node_tree
    nodes, links = nt.nodes, nt.links
    bsdf = nodes.get('Principled BSDF')

    tc = nodes.new('ShaderNodeTexCoord')
    mp = nodes.new('ShaderNodeMapping')
    mp.inputs['Scale'].default_value = (1.5, 10.0, 2.0)
    links.new(tc.outputs['Object'], mp.inputs['Vector'])

    noise = nodes.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value = 4.5
    noise.inputs['Detail'].default_value = 6.0
    noise.inputs['Roughness'].default_value = 0.62
    noise.inputs['Distortion'].default_value = 1.6
    links.new(mp.outputs['Vector'], noise.inputs['Vector'])

    mix = nodes.new('ShaderNodeMix')
    mix.data_type = 'RGBA'
    mix.inputs['A'].default_value = hex_to_rgba(col_a, 1.0)
    mix.inputs['B'].default_value = hex_to_rgba(col_b, 1.0)
    links.new(noise.outputs['Fac'], mix.inputs['Factor'])
    links.new(mix.outputs['Result'], bsdf.inputs['Base Color'])

    bsdf.inputs['Roughness'].default_value = roughness
    if 'Coat Weight' in bsdf.inputs:
        bsdf.inputs['Coat Weight'].default_value = 0.14
        bsdf.inputs['Coat Roughness'].default_value = 0.30
    return mat


def make_uv_plane(name, width, height, mat, loc=(0, 0, 0), rot=(0, 0, 0), parent=None, col=None, shadow=True):
    """Flat XY plane centered at origin facing +Z with clean (0..1) UVs."""
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new('UVMap')
    hw, hh = width * 0.5, height * 0.5
    v0 = bm.verts.new((-hw, -hh, 0.0))
    v1 = bm.verts.new((hw, -hh, 0.0))
    v2 = bm.verts.new((hw, hh, 0.0))
    v3 = bm.verts.new((-hw, hh, 0.0))
    f = bm.faces.new((v0, v1, v2, v3))
    for loop, uv in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
        loop[uv_layer].uv = uv
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc
    obj.rotation_mode = 'XYZ'
    obj.rotation_euler = rot
    obj.data.materials.append(mat)
    obj.visible_shadow = shadow
    link_obj(obj, col)
    if parent is not None:
        obj.parent = parent
    return obj


def make_closed_book(name, cover_tex, spine_color='#1D4ED8', size=(0.21, 0.28, 0.044), loc=(0, 0, 0), rot=(0, 0, 0), parent=None, col=None):
    """Detailed closed Chinese university textbook with spine, ivory page block, and textured front cover!"""
    root = make_empty(name, loc=loc, rot=rot, parent=parent, col=col)
    w, d, h = size
    m_spine = make_mat(f'{name}_spine', spine_color, roughness=0.42, coat=0.12)
    m_pages = make_mat('BookPagesIvory', '#F3EDE0', roughness=0.72)
    m_cover = make_image_mat(f'Mat_{cover_tex}', cover_tex, roughness=0.36, coat=0.16)

    # Hardcover back + spine + inner page block
    make_rbox(f'{name}_pages', (w * 0.94, d * 0.95, h * 0.84), bevel=0.003, loc=(w * 0.02, 0, 0), mat=m_pages, parent=root, col=col)
    make_rbox(f'{name}_back', (w, d, h * 0.14), bevel=0.003, loc=(0, 0, -h * 0.43), mat=m_spine, parent=root, col=col)
    make_rbox(f'{name}_topbase', (w, d, h * 0.14), bevel=0.003, loc=(0, 0, h * 0.43), mat=m_spine, parent=root, col=col)
    make_rbox(f'{name}_spine_b', (w * 0.09, d, h), bevel=0.005, loc=(-w * 0.46, 0, 0), mat=m_spine, parent=root, col=col)

    # Textured cover decal on top face
    make_uv_plane(f'{name}_cover_art', w * 0.96, d * 0.96, m_cover, loc=(0.002, 0, h * 0.505), parent=root, col=col, shadow=False)
    return root


def make_open_gaoshu_book(name='HeroOpenGaoshu', loc=(0, -0.22, 0.846), rot=(0, 0, 0), col=None):
    """Hero open 《高等数学》 textbook with gently arched 3D double-page spread!"""
    root = make_empty(name, loc=loc, rot=rot, col=col)
    m_cover = make_mat('GaoshuBlueCover', '#1D4ED8', roughness=0.38, coat=0.14)
    m_pages = make_mat('BookPagesIvory', '#F3EDE0', roughness=0.72)
    m_spread = make_image_mat('Mat_GaoshuSpread', 'book_gaoshu_pages.png', roughness=0.58)

    bw, bd = 0.44, 0.30
    # Blue open hardcover board underneath
    make_rbox(f'{name}_board', (bw + 0.024, bd + 0.018, 0.009), bevel=0.003, loc=(0, 0, 0.0045), mat=m_cover, parent=root, col=col)
    # Thick lower page stack blocks (left and right halves)
    make_rbox(f'{name}_stack_L', (bw * 0.48, bd * 0.96, 0.022), bevel=0.003, loc=(-bw * 0.25, 0, 0.019), mat=m_pages, parent=root, col=col)
    make_rbox(f'{name}_stack_R', (bw * 0.48, bd * 0.96, 0.022), bevel=0.003, loc=(bw * 0.25, 0, 0.019), mat=m_pages, parent=root, col=col)

    # Smooth gently arched open double-page surface with crisp formula UVs
    nx, ny = 32, 12
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new('UVMap')
    grid = []
    for iy in range(ny + 1):
        v = iy / ny
        py = (v - 0.5) * (bd * 0.95)
        row = []
        for ix in range(nx + 1):
            u = ix / nx
            px = (u - 0.5) * (bw * 0.96)
            # Gentle open-book page arch: dips smoothly at center spine (u=0.5), arches up on each page
            dist_center = abs(u - 0.5) * 2.0  # 0 at spine, 1 at outer edge
            arch = 0.012 * math.sin(dist_center * math.pi) * (0.4 + 0.6 * dist_center)
            dip = -0.008 * math.exp(-((u - 0.5) / 0.08) ** 2)
            pz = 0.031 + arch + dip
            row.append(bm.verts.new((px, py, pz)))
        grid.append(row)
    for iy in range(ny):
        for ix in range(nx):
            f = bm.faces.new((grid[iy][ix], grid[iy][ix + 1], grid[iy + 1][ix + 1], grid[iy + 1][ix]))
            uvs = ((ix / nx, iy / ny), ((ix + 1) / nx, iy / ny), ((ix + 1) / nx, (iy + 1) / ny), (ix / nx, (iy + 1) / ny))
            for loop, uv in zip(f.loops, uvs):
                loop[uv_layer].uv = uv
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(f'{name}_pages_mesh')
    bm.to_mesh(mesh)
    bm.free()
    pg_obj = bpy.data.objects.new(f'{name}_pages_top', mesh)
    pg_obj.data.materials.append(m_spread)
    set_smooth(pg_obj)
    link_obj(pg_obj, col)
    pg_obj.parent = root
    return root


def make_memory_bread_slice(name, tex_filename='toast_blank.png', size=(0.168, 0.180, 0.024), bitten=False, loc=(0, 0, 0), rot=(0, 0, 0), parent=None, col=None):
    """Plump Japanese milk-toast / Doraemon Memory Bread slice with rounded crust & UV-mapped printed top face!
    Local frame: lies flat in XY with printed face on +Z (and also underside -Z if flipped), thickness along Z.
    When `bitten=True`, carves a clean stylized bite crescent out of the top-right corner!
    """
    root = make_empty(name, loc=loc, rot=rot, parent=parent, col=col)
    w, h, thick = size
    m_crust = make_mat('ToastGoldenCrust', '#8A4816', roughness=0.74)
    m_crumb = make_image_mat(f'Mat_{tex_filename}', tex_filename, roughness=0.76)

    # Build classic rounded-crown Pullman toast contour in 2D (x, y)
    pts = []
    n_pts = 48
    hw, hh = w * 0.5, h * 0.5
    # Generate perimeter going counter-clockwise
    for i in range(n_pts):
        a = 2.0 * math.pi * i / n_pts
        ca, sa = math.cos(a), math.sin(a)
        # Superellipse square base + slight crown dome on +Y top edge
        sx = math.copysign(abs(ca) ** 0.42, ca) * hw
        sy = math.copysign(abs(sa) ** 0.42, sa) * hh
        if sy > 0.25 * hh:
            # Classic toast crown bulge slightly wider near top + rounded top arch
            t_top = (sy - 0.25 * hh) / (0.75 * hh)
            sx *= 1.0 + 0.055 * math.sin(t_top * math.pi)
            sy += 0.012 * math.cos((sx / (hw * 1.1)) * math.pi * 0.5)
        if bitten:
            # Carve a crisp, unmistakable cartoon crescent BITE out of top-right corner (+X, +Y)!
            bx, by, br = hw * 0.96, hh * 0.92, w * 0.48
            dx, dy = sx - bx, sy - by
            dist = math.hypot(dx, dy)
            if dist < br:
                # Project smoothly onto the INWARD-facing concave arc of the bite circle!
                ang = math.atan2(dy, dx)
                # Keep angle pointing inward toward toast center (-3pi/4 quadrant)
                sx = bx + math.cos(ang) * br
                sy = by + math.sin(ang) * br
                # Clamp cleanly inside toast bounding box
                sx = max(-hw * 0.96, min(hw * 0.96, sx))
                sy = max(-hh * 0.96, min(hh * 0.98, sy))
        pts.append((sx, sy))

    # Create extruded beveled loaf mesh with 2 material slots: 0=crust (sides), 1=crumb (top & bottom faces)
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new('UVMap')
    hz = thick * 0.5
    v_top = [bm.verts.new((x, y, hz)) for x, y in pts]
    v_bot = [bm.verts.new((x, y, -hz)) for x, y in pts]

    f_top = bm.faces.new(v_top)
    f_top.material_index = 1
    f_bot = bm.faces.new(list(reversed(v_bot)))
    f_bot.material_index = 1

    n = len(pts)
    for i in range(n):
        j = (i + 1) % n
        fs = bm.faces.new((v_bot[i], v_bot[j], v_top[j], v_top[i]))
        fs.material_index = 0

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    # Softly bevel top & bottom rim edges so toast looks plush & fluffy!
    rim_edges = [e for e in bm.edges if abs(e.verts[0].co.z - e.verts[1].co.z) < 1e-4]
    bmesh.ops.bevel(bm, geom=rim_edges, offset=thick * 0.24, segments=3, profile=0.55, affect='EDGES', clamp_overlap=True)

    # Assign planar top/bottom UVs cleanly mapped to (0..1) so printed formulas center perfectly!
    for f in bm.faces:
        if f.normal.z > 0.5:
            f.material_index = 1
            for loop in f.loops:
                u = (loop.vert.co.x / w) + 0.5
                v = (loop.vert.co.y / h) + 0.5
                loop[uv_layer].uv = (max(0.02, min(0.98, u)), max(0.02, min(0.98, v)))
        elif f.normal.z < -0.5:
            f.material_index = 1
            for loop in f.loops:
                u = (-loop.vert.co.x / w) + 0.5
                v = (loop.vert.co.y / h) + 0.5
                loop[uv_layer].uv = (max(0.02, min(0.98, u)), max(0.02, min(0.98, v)))
        else:
            f.material_index = 0

    mesh = bpy.data.meshes.new(f'{name}_mesh')
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(f'{name}_body', mesh)
    obj.data.materials.append(m_crust)
    obj.data.materials.append(m_crumb)
    set_smooth(obj)
    link_obj(obj, col)
    obj.parent = root
    return root


def make_desk_lamp(name='DeskLamp', loc=(-0.74, 0.02, 0.842), rot=(0, 0, -0.45), col=None):
    """Pixar-inspired warm cream & brass architect desk lamp casting golden study glow!"""
    root = make_empty(name, loc=loc, rot=rot, col=col)
    m_cream = make_mat('LampCream', '#F1ECE1', roughness=0.28, coat=0.35)
    m_brass = make_mat('LampBrass', '#D4A853', roughness=0.24, metallic=0.88)
    m_bulb = make_mat('LampBulbGlow', '#FFF7D6', roughness=0.1, emission='#FFE299', emission_strength=9.5)

    # Heavy weighted base
    make_cylinder(f'{name}_base', 0.105, 0.095, 0.028, segments=28, bevel=0.008, loc=(0, 0, 0.014), mat=m_cream, parent=root, col=col)
    make_cylinder(f'{name}_stem', 0.016, 0.014, 0.055, loc=(0, 0, 0.052), mat=m_brass, parent=root, col=col)
    # Lower articulated arm leaning slightly back-left
    make_capsule(f'{name}_arm1', 0.012, 0.34, loc=(-0.05, 0.02, 0.23), rot=(-0.10, -0.28, 0), mat=m_brass, parent=root, col=col)
    make_sphere(f'{name}_joint', 0.024, loc=(-0.10, 0.04, 0.40), mat=m_brass, parent=root, col=col)
    # Upper arm arching right over the desk hero book!
    make_capsule(f'{name}_arm2', 0.011, 0.32, loc=(0.04, -0.04, 0.49), rot=(0.45, 1.05, 0), mat=m_brass, parent=root, col=col)
    # Lamp shade dome aimed down-right toward center desk
    shade_piv = make_empty(f'{name}_shade_piv', loc=(0.18, -0.10, 0.56), rot=(0.48, 0.55, 0.0), parent=root, col=col)
    make_cylinder(f'{name}_shade_top', 0.045, 0.032, 0.055, segments=24, loc=(0, 0, 0.04), mat=m_brass, parent=shade_piv, col=col)
    make_cylinder(f'{name}_shade_cone', 0.115, 0.046, 0.125, segments=28, bevel=0.005, loc=(0, 0, -0.035), mat=m_cream, parent=shade_piv, col=col)
    bulb = make_sphere(f'{name}_bulb', 0.036, loc=(0, 0, -0.055), mat=m_bulb, parent=shade_piv, col=col)
    bulb.visible_shadow = False
    return root


def make_countdown_clock(name='CountdownClock', loc=(-0.44, -0.35, 0.844), rot=(0, 0, 0.28), col=None):
    """Sleek modern digital countdown alarm clock displaying glowing red 00:59:59!"""
    root = make_empty(name, loc=loc, rot=rot, col=col)
    m_body = make_mat('ClockSlateBody', '#1E293B', roughness=0.28, coat=0.35)
    m_trim = make_mat('ClockAccent', '#475569', roughness=0.32, metallic=0.65)
    m_screen = make_image_mat('Mat_Clock005959', 'clock_005959.png', roughness=0.14, emission_strength=2.6, coat=0.55)

    # Wedge body tilted slightly back so face reads cleanly to camera
    make_rbox(f'{name}_case', (0.23, 0.075, 0.118), bevel=0.014, loc=(0, 0, 0.058), rot=(-0.18, 0, 0), mat=m_body, parent=root, col=col)
    make_rbox(f'{name}_foot', (0.19, 0.088, 0.014), bevel=0.005, loc=(0, 0.005, 0.007), mat=m_trim, parent=root, col=col)
    # Emissive display plane facing -Y (rotated +90° around X minus wedge tilt)
    scr = make_uv_plane(
        f'{name}_screen', 0.205, 0.098, m_screen,
        loc=(0, -0.0385, 0.060), rot=(math.pi / 2 - 0.18, 0, 0),
        parent=root, col=col, shadow=False,
    )
    return root


def make_cola_can(name='ColaCan', loc=(0.56, -0.34, 0.844), rot=(0, 0, -0.35), col=None):
    """Glossy chilled red ICE COLA aluminum can prop."""
    root = make_empty(name, loc=loc, rot=rot, col=col)
    m_alu = make_mat('ColaAluminum', '#E2E8F0', roughness=0.18, metallic=0.92)
    m_red = make_mat('ColaRed', '#DC2626', roughness=0.22, coat=0.45)

    make_cylinder(f'{name}_body', 0.036, 0.036, 0.115, segments=28, loc=(0, 0, 0.064), mat=m_red, parent=root, col=col)
    make_cylinder(f'{name}_bot', 0.031, 0.036, 0.012, segments=28, loc=(0, 0, 0.006), mat=m_alu, parent=root, col=col)
    make_cylinder(f'{name}_top', 0.036, 0.030, 0.014, segments=28, loc=(0, 0, 0.128), mat=m_alu, parent=root, col=col)
    # White dynamic stripe band
    make_cylinder(f'{name}_band', 0.0368, 0.0368, 0.018, segments=28, loc=(0, 0, 0.048), mat=make_mat('ColaWhite', '#F8FAFC', roughness=0.25), parent=root, col=col)
    return root


def make_book_tower(name, base_loc, books_spec, col=None):
    """Build a realistic half-meter tall exam textbook tower on the study desk!"""
    root = make_empty(name, loc=base_loc, col=col)
    z_cursor = 0.0
    for idx, (cover_tex, spine_col, bw, bd, bh, yaw_deg, dx, dy) in enumerate(books_spec):
        make_closed_book(
            f'{name}_b{idx}', cover_tex, spine_color=spine_col,
            size=(bw, bd, bh),
            loc=(dx, dy, z_cursor + bh * 0.5),
            rot=(0, 0, math.radians(yaw_deg)),
            parent=root, col=col,
        )
        z_cursor += bh + 0.001
    return root


def make_dorm_room(col=None):
    """Deep cozy college dorm room with rich background landmarks & OPEN -Y side for Hitchcock Dolly Zoom!"""
    room = make_empty('DormRoomRoot', col=col)
    m_floor = make_wood_mat('DormFloorOak', '#9F744A', '#7E5734', roughness=0.48)
    m_wall = make_mat('DormWallCream', '#EAE2D3', roughness=0.78)
    m_wainscot = make_wood_mat('DormWainscot', '#BA8B5C', '#986B3F', roughness=0.52)
    m_trim = make_mat('DormWoodTrim', '#7A5432', roughness=0.48)
    m_ceil = make_mat('DormCeiling', '#DDD5C5', roughness=0.85)
    m_shelf = make_wood_mat('BookshelfOak', '#A97848', '#875B32', roughness=0.46)
    m_night = make_mat('NightSkyOutside', '#0B1730', roughness=0.9, emission='#0F2347', emission_strength=0.85)
    m_city_bldg = make_mat('NightCityBldg', '#060D1E', roughness=0.85)
    m_city_win = make_mat('NightCityWin', '#FDE68A', roughness=0.2, emission='#FCD34D', emission_strength=3.6)
    m_blind = make_mat('WindowBlindWood', '#D9C8AE', roughness=0.55)
    m_fairy_bulb = make_mat('FairyBulbWarm', '#FEF3C7', roughness=0.1, emission='#FDE047', emission_strength=7.5)
    m_wire = make_mat('FairyWire', '#334155', roughness=0.6)

    # Floor extending smoothly to y = -6.5m so telephoto camera at y=-5.5m never sees void!
    make_rbox('DormFloor', (6.4, 10.6, 0.08), bevel=0.0, loc=(0, -1.5, -0.04), mat=m_floor, parent=room, col=col)
    # Ceiling (z = 3.20m)
    make_rbox('DormCeiling', (6.4, 10.6, 0.10), bevel=0.0, loc=(0, -1.5, 3.25), mat=m_ceil, parent=room, col=col)

    # Side Walls (x = ±2.25m, extending from y = -2.0m to y = +3.2m) + Vertical wood slats for INSANE Dolly Zoom parallax!
    for side, sx in (('L', -1), ('R', 1)):
        wx = sx * 2.25
        make_rbox(f'Wall_{side}', (0.10, 5.4, 3.30), bevel=0.0, loc=(wx, 0.60, 1.60), mat=m_wall, parent=room, col=col)
        make_rbox(f'Wainscot_{side}', (0.04, 5.4, 1.02), bevel=0.006, loc=(wx - sx * 0.05, 0.60, 0.51), mat=m_wainscot, parent=room, col=col)
        make_rbox(f'ChairRail_{side}', (0.06, 5.4, 0.055), bevel=0.008, loc=(wx - sx * 0.06, 0.60, 1.03), mat=m_trim, parent=room, col=col)
        for yi, py in enumerate((-1.2, -0.4, 0.4, 1.2, 2.0, 2.8)):
            make_rbox(f'Slat_{side}_{yi}', (0.045, 0.055, 2.18), bevel=0.006, loc=(wx - sx * 0.055, py, 2.12), mat=m_trim, parent=room, col=col)

    # Back Wall (y = +3.10m) with recessed night window opening on the right!
    # Left solid section (x = -2.25 .. +0.30)
    make_rbox('BackWall_Left', (2.60, 0.14, 3.30), bevel=0.0, loc=(-0.98, 3.12, 1.60), mat=m_wall, parent=room, col=col)
    # Right solid framing around window (window spans x = +0.32 .. +1.68, z = 1.02 .. 2.52)
    make_rbox('BackWall_RightEdge', (0.65, 0.14, 3.30), bevel=0.0, loc=(1.98, 3.12, 1.60), mat=m_wall, parent=room, col=col)
    make_rbox('BackWall_UnderWin', (1.42, 0.14, 1.04), bevel=0.0, loc=(1.00, 3.12, 0.52), mat=m_wall, parent=room, col=col)
    make_rbox('BackWall_OverWin', (1.42, 0.14, 0.78), bevel=0.0, loc=(1.00, 3.12, 2.89), mat=m_wall, parent=room, col=col)
    make_rbox('BackWainscot', (4.50, 0.04, 1.02), bevel=0.006, loc=(0.0, 3.04, 0.51), mat=m_wainscot, parent=room, col=col)

    # Window Frame + Wooden Blinds + Midnight Skyline Backdrop behind window!
    win_cx, win_cz, win_w, win_h = 1.00, 1.77, 1.36, 1.50
    make_rbox('WinFrame_B', (win_w + 0.12, 0.18, 0.06), bevel=0.008, loc=(win_cx, 3.06, win_cz - win_h * 0.5), mat=m_trim, parent=room, col=col)
    make_rbox('WinFrame_T', (win_w + 0.12, 0.18, 0.06), bevel=0.008, loc=(win_cx, 3.06, win_cz + win_h * 0.5), mat=m_trim, parent=room, col=col)
    make_rbox('WinFrame_L', (0.06, 0.18, win_h), bevel=0.008, loc=(win_cx - win_w * 0.5, 3.06, win_cz), mat=m_trim, parent=room, col=col)
    make_rbox('WinFrame_R', (0.06, 0.18, win_h), bevel=0.008, loc=(win_cx + win_w * 0.5, 3.06, win_cz), mat=m_trim, parent=room, col=col)
    make_rbox('WinMullion_V', (0.035, 0.06, win_h), bevel=0.004, loc=(win_cx, 3.12, win_cz), mat=m_trim, parent=room, col=col)
    make_rbox('WinMullion_H', (win_w, 0.06, 0.035), bevel=0.004, loc=(win_cx, 3.12, win_cz + 0.18), mat=m_trim, parent=room, col=col)
    # Partially pulled-up wooden blinds at top of window
    for bi in range(6):
        make_rbox(f'Blind_{bi}', (win_w - 0.06, 0.045, 0.012), bevel=0.002, loc=(win_cx, 3.04, win_cz + 0.65 - bi * 0.065), rot=(0.25, 0, 0), mat=m_blind, parent=room, col=col)

    # Midnight city skyline plane outside window (y = +3.65m)
    make_rbox('NightSkyPanel', (2.6, 0.05, 2.4), bevel=0.0, loc=(win_cx, 3.72, 1.80), mat=m_night, parent=room, col=col)
    rng = random.Random(77)
    for bi, (bx, bw, bh) in enumerate(((0.42, 0.36, 1.05), (0.84, 0.42, 1.38), (1.32, 0.38, 1.15), (1.72, 0.34, 0.95))):
        make_rbox(f'CityBldg_{bi}', (bw, 0.08, bh), bevel=0.0, loc=(bx, 3.60, 0.85 + bh * 0.5), mat=m_city_bldg, parent=room, col=col)
        for wr in range(4):
            for wc in range(3):
                if rng.random() > 0.38:
                    wx = bx - bw * 0.28 + wc * (bw * 0.28)
                    wz = 1.12 + wr * 0.18
                    if wz < 0.85 + bh - 0.08:
                        make_rbox(f'CityW_{bi}_{wr}_{wc}', (0.045, 0.02, 0.065), bevel=0.0, loc=(wx, 3.55, wz), mat=m_city_win, parent=room, col=col)

    # Tall Dorm Bookshelf on Back-Left (x = -1.28, y = +2.78) packed with colorful books!
    bs_root = make_empty('DormBookshelf', loc=(-1.26, 2.78, 0.0), parent=room, col=col)
    bs_w, bs_d, bs_h = 1.18, 0.38, 2.38
    make_rbox('BS_Back', (bs_w, 0.03, bs_h), bevel=0.003, loc=(0, bs_d * 0.48, bs_h * 0.5), mat=m_shelf, parent=bs_root, col=col)
    for sx in (-1, 1):
        make_rbox(f'BS_Side_{sx}', (0.045, bs_d, bs_h), bevel=0.005, loc=(sx * bs_w * 0.48, 0, bs_h * 0.5), mat=m_shelf, parent=bs_root, col=col)
    shelf_zs = (0.06, 0.52, 0.98, 1.44, 1.90, 2.35)
    book_palette = ['#1D4ED8', '#DC2626', '#047857', '#D97706', '#6D28D9', '#0284C7', '#BE123C', '#334155', '#EA580C']
    shelf_mats = [make_mat(f'ShelfBook_{i}', c, roughness=0.48) for i, c in enumerate(book_palette)]
    for si, sz in enumerate(shelf_zs):
        make_rbox(f'BS_Shelf_{si}', (bs_w, bs_d, 0.038), bevel=0.004, loc=(0, 0, sz), mat=m_shelf, parent=bs_root, col=col)
        if si < len(shelf_zs) - 1:
            # Fill shelf with varied books
            cx = -bs_w * 0.43
            bi = 0
            while cx < bs_w * 0.39:
                if rng.random() < 0.14:
                    cx += 0.09
                    continue
                tk = rng.uniform(0.032, 0.062)
                bh = rng.uniform(0.24, 0.34)
                bd = rng.uniform(0.20, 0.27)
                lean = rng.uniform(-0.06, 0.06)
                make_rbox(
                    f'BS_Bk_{si}_{bi}', (tk, bd, bh), bevel=0.004,
                    loc=(cx + tk * 0.5, -0.02, sz + 0.02 + bh * 0.5),
                    rot=(0, lean, 0),
                    mat=rng.choice(shelf_mats), parent=bs_root, col=col,
                )
                cx += tk + 0.006
                bi += 1

    # December Finals Countdown Wall Calendar cleanly above & left of Xiaojiu's head!
    m_cal = make_image_mat('Mat_WallCalDec', 'wall_calendar_dec.png', roughness=0.55)
    make_rbox('CalFrame', (0.64, 0.03, 0.78), bevel=0.008, loc=(-0.22, 3.04, 2.08), mat=m_trim, parent=room, col=col)
    make_uv_plane(
        'CalArt', 0.58, 0.72, m_cal,
        loc=(-0.22, 3.022, 2.08), rot=(math.pi / 2, 0, 0),
        parent=room, col=col, shadow=False,
    )

    # Cozy Dorm Fairy Lights strung gently across the upper back wall for dreamy bokeh orbs!
    n_bulbs = 15
    for i in range(n_bulbs):
        t = i / (n_bulbs - 1)
        fx = -1.75 + t * 3.45
        sag = 0.24 * math.sin(t * math.pi)
        fz = 2.66 - sag
        b = make_sphere(f'FairyBulb_{i}', 0.024, loc=(fx, 2.94, fz), mat=m_fairy_bulb, parent=room, col=col)
        b.visible_shadow = False
        make_cylinder(f'FairyCap_{i}', 0.008, 0.008, 0.022, loc=(fx, 2.94, fz + 0.026), mat=m_wire, parent=room, col=col)

    return room


def make_desk_and_chair(col=None):
    """Build the warm oak study desk + ergonomic dorm chair."""
    grp = make_empty('DeskChairGroup', col=col)
    m_oak = make_wood_mat('DeskOakTop', '#C89864', '#A67545', roughness=0.40)
    m_leg = make_mat('DeskMetalLeg', '#1E293B', roughness=0.32, metallic=0.72)
    m_pad = make_mat('DeskMatSlate', '#283548', roughness=0.74)
    m_chair = make_mat('ChairFabric', '#334155', roughness=0.72)
    m_chrome = make_mat('ChairChrome', '#CBD5E1', roughness=0.18, metallic=0.92)

    # Tabletop: surface at z = 0.840m, y = -0.62 .. +0.10 (center y = -0.26, depth = 0.72m, width = 2.08m)
    make_rbox('DeskTop', (2.08, 0.72, 0.052), bevel=0.012, loc=(0.0, -0.26, 0.814), mat=m_oak, parent=grp, col=col)
    # Dark slate desk pad right in hero zone for dramatic contrast with book & bread!
    make_rbox('DeskPad', (0.98, 0.50, 0.007), bevel=0.003, loc=(0.0, -0.25, 0.842), mat=m_pad, parent=grp, col=col)

    # Sleek steel frame legs
    for sx in (-0.96, 0.96):
        make_rbox(f'DeskLegF_{sx}', (0.048, 0.048, 0.80), bevel=0.006, loc=(sx, -0.56, 0.40), mat=m_leg, parent=grp, col=col)
        make_rbox(f'DeskLegB_{sx}', (0.048, 0.048, 0.80), bevel=0.006, loc=(sx, 0.04, 0.40), mat=m_leg, parent=grp, col=col)
        make_rbox(f'DeskBar_{sx}', (0.044, 0.62, 0.044), bevel=0.005, loc=(sx, -0.26, 0.14), mat=m_leg, parent=grp, col=col)
    make_rbox('DeskCrossbar', (1.92, 0.036, 0.048), bevel=0.005, loc=(0.0, -0.52, 0.76), mat=m_leg, parent=grp, col=col)

    # Dorm chair positioned neatly under Xiaojiu (at y = +0.30)
    ch = make_empty('DormChair', loc=(0.0, 0.32, 0.0), parent=grp, col=col)
    make_rbox('ChairSeat', (0.56, 0.50, 0.085), bevel=0.028, loc=(0, 0.02, 0.44), mat=m_chair, parent=ch, col=col)
    make_rbox('ChairBack', (0.54, 0.08, 0.62), bevel=0.030, loc=(0, 0.25, 0.82), rot=(0.08, 0, 0), mat=m_chair, parent=ch, col=col)
    make_cylinder('ChairStem', 0.032, 0.032, 0.34, loc=(0, 0.02, 0.24), mat=m_chrome, parent=ch, col=col)
    for ai in range(5):
        a = ai * (2.0 * math.pi / 5.0)
        make_rbox(f'ChairBase_{ai}', (0.04, 0.30, 0.032), bevel=0.008, loc=(math.sin(a) * 0.14, 0.02 + math.cos(a) * 0.14, 0.055), rot=(0, 0, -a), mat=m_leg, parent=ch, col=col)
    return grp


def setup_dorm_lighting(col=None):
    """Pixar moody midnight-study warm-key vs. cool-window-rim lighting rig (rich contrast, zero paper washout!)."""
    # 1. Warm Practical Desk Lamp Key Light (golden pool right over book, toast & Xiaojiu's face!)
    key_lamp = add_light('Key_DeskLamp', kind='AREA', energy=36.0, color='#FFC978', loc=(-0.50, -0.18, 1.44), size=0.38, col=col)
    aim_object_at(key_lamp, Vector((0.02, -0.10, 0.96)))

    # 2. Front Soft Studio Beauty Fill (restrained so paper formulas stay crisp & shadows stay cinematic!)
    fill_front = add_light('Fill_FrontSoft', kind='AREA', energy=32.0, color='#FFEBD4', loc=(0.85, -1.65, 1.70), size=1.45, col=col)
    aim_object_at(fill_front, Vector((0.0, 0.15, 1.25)))

    # 3. Cool Midnight Window Rim Light (carves luminous blue rim along hair, ahoge & hoodie!)
    rim_moon = add_light('Rim_MidnightWindow', kind='AREA', energy=165.0, color='#60A5FA', loc=(1.15, 2.75, 2.10), size=1.20, col=col)
    aim_object_at(rim_moon, Vector((0.0, 0.25, 1.35)))

    # 4. Warm Ambient Room Bounce so background bookshelf & December calendar read cleanly without flooding desk!
    amb_back = add_light('Bounce_BackWarm', kind='AREA', energy=42.0, color='#FFE0B2', loc=(-0.85, 1.25, 2.55), size=1.90, col=col)
    aim_object_at(amb_back, Vector((-0.55, 2.85, 1.65)))

    # 5. Subtle Left-Rim Hair Kicker
    rim_left = add_light('Rim_LeftSoft', kind='AREA', energy=34.0, color='#93C5FD', loc=(-1.65, 0.95, 1.95), size=1.10, col=col)
    aim_object_at(rim_left, Vector((0.0, 0.25, 1.35)))

    return {'key_lamp': key_lamp, 'fill_front': fill_front, 'rim_moon': rim_moon, 'amb_back': amb_back, 'rim_left': rim_left}


def build_dorm_study_scene(samples=24):
    """Build complete reusable EP03 Dorm Study base scene and return handles dict."""
    clear_scene()
    scene = bpy.context.scene
    configure_eevee_studio(
        scene, res_x=1080, res_y=1920, fps=30, samples=samples,
        motion_blur=True, shutter=0.42, bloom_strength=0.14, bloom_threshold=1.18, raytracing=True,
    )
    scene.view_settings.exposure = -0.14
    set_world_bg(scene, color='#0A1326', strength=0.22)

    col_room = ensure_collection('DormRoom')
    col_props = ensure_collection('DeskProps')
    col_char = ensure_collection('Characters')
    col_fx = ensure_collection('FX')
    col_lights = ensure_collection('Lights')

    room = make_dorm_room(col=col_room)
    desk = make_desk_and_chair(col=col_room)

    # Desk Hero Props — composed specifically for 9:16 portrait vertical safe framing!
    open_book = make_open_gaoshu_book(loc=(-0.01, -0.22, 0.846), rot=(0, 0, 0.02), col=col_props)
    clock = make_countdown_clock(loc=(-0.31, -0.40, 0.845), rot=(0, 0, 0.24), col=col_props)
    clock.scale = (0.84, 0.84, 0.84)
    lamp = make_desk_lamp(loc=(-0.56, 0.04, 0.841), rot=(0, 0, -0.52), col=col_props)
    cola = make_cola_can(loc=(0.45, -0.10, 0.842), rot=(0, 0, -0.35), col=col_props)

    # Ceramic Plate + 4 Extra Memory Bread Slices waiting on right desk!
    plate_root = make_empty('BreadPlateGroup', loc=(0.34, -0.32, 0.844), col=col_props)
    m_plate = make_mat('CeramicPlate', '#F8FAFC', roughness=0.18, coat=0.65)
    make_cylinder('PlateBase', 0.115, 0.132, 0.014, segments=32, bevel=0.005, loc=(0, 0, 0.007), mat=m_plate, parent=plate_root, col=col_props)
    make_cylinder('PlateInner', 0.095, 0.095, 0.006, segments=32, loc=(0, 0, 0.013), mat=make_mat('PlateRimLine', '#E2E8F0', roughness=0.22), parent=plate_root, col=col_props)
    for si in range(4):
        make_memory_bread_slice(
            f'StackToast_{si}', tex_filename='toast_blank.png',
            size=(0.145, 0.155, 0.021),
            loc=(0.004 * (si % 2 - 0.5), 0.003 * (si - 1.5), 0.025 + si * 0.022),
            rot=(0, 0, math.radians(-8 + si * 7)),
            parent=plate_root, col=col_props,
        )

    # Half-Meter Tall Exam Book Mountains framing Left & Right edges of the 9:16 portrait shot!
    left_books = [
        ('book_gaoshu_cover.png', '#1D4ED8', 0.23, 0.30, 0.052, 6, 0.0, 0.0),
        ('book_xiandai_cover.png', '#6D28D9', 0.22, 0.29, 0.048, -5, 0.01, -0.01),
        ('book_gailv_cover.png', '#C2410C', 0.22, 0.29, 0.050, 9, -0.01, 0.01),
        ('book_xiaosi_cover.png', '#B91C1C', 0.21, 0.28, 0.046, -8, 0.01, 0.0),
        ('book_cet_cover.png', '#047857', 0.20, 0.27, 0.048, 4, 0.0, -0.01),
        ('book_gaoshu_cover.png', '#1D4ED8', 0.21, 0.28, 0.046, -11, -0.01, 0.01),
        ('book_xiaosi_cover.png', '#B91C1C', 0.20, 0.27, 0.044, 7, 0.01, 0.0),
        ('book_cet_cover.png', '#047857', 0.19, 0.26, 0.042, -4, 0.0, 0.0),
    ]
    right_books = [
        ('book_xiaosi_cover.png', '#B91C1C', 0.23, 0.30, 0.052, -7, 0.0, 0.0),
        ('book_gaoshu_cover.png', '#1D4ED8', 0.22, 0.29, 0.050, 8, -0.01, 0.01),
        ('book_cet_cover.png', '#047857', 0.22, 0.28, 0.048, -6, 0.01, -0.01),
        ('book_gailv_cover.png', '#C2410C', 0.21, 0.28, 0.048, 11, 0.0, 0.0),
        ('book_xiandai_cover.png', '#6D28D9', 0.21, 0.28, 0.046, -9, -0.01, 0.01),
        ('book_gaoshu_cover.png', '#1D4ED8', 0.20, 0.27, 0.048, 5, 0.01, 0.0),
        ('book_xiaosi_cover.png', '#B91C1C', 0.20, 0.27, 0.045, -12, 0.0, -0.01),
        ('book_cet_cover.png', '#047857', 0.19, 0.26, 0.044, 6, 0.0, 0.0),
        ('book_gaoshu_cover.png', '#1D4ED8', 0.19, 0.26, 0.044, -3, 0.0, 0.0),
    ]
    tower_L = make_book_tower('BookTower_L', (-0.58, -0.20, 0.842), left_books, col=col_props)
    tower_R = make_book_tower('BookTower_R', (0.59, -0.18, 0.842), right_books, col=col_props)

    # Cute Pen Holder + Highlighters on back-right of desk
    pen_cup = make_empty('PenCup', loc=(0.36, 0.00, 0.842), col=col_props)
    make_cylinder('PenCupBody', 0.038, 0.042, 0.105, segments=24, bevel=0.005, loc=(0, 0, 0.052), mat=make_mat('CupTeal', '#0D9488', roughness=0.35), parent=pen_cup, col=col_props)
    for pi, (pc, px, py, prx, pry) in enumerate((('#FACC15', -0.012, 0.008, 0.12, -0.14), ('#EF4444', 0.014, -0.006, -0.15, 0.10), ('#38BDF8', 0.002, 0.012, 0.08, 0.16))):
        make_cylinder(f'Pen_{pi}', 0.006, 0.006, 0.155, loc=(px, py, 0.092), rot=(prx, pry, 0), mat=make_mat(f'PenM_{pi}', pc, roughness=0.3), parent=pen_cup, col=col_props)

    # Hero Animatable Memory Bread Controller (swaps seamlessly between Blank -> Printed -> Bitten!)
    hero_toast_ctrl = make_empty('HeroToastCtrl', loc=(-0.09, -0.22, 0.90), col=col_props)
    toast_blank = make_memory_bread_slice('HeroToast_Blank', 'toast_blank.png', size=(0.168, 0.180, 0.024), bitten=False, parent=hero_toast_ctrl, col=col_props)
    toast_printed = make_memory_bread_slice('HeroToast_Printed', 'toast_gaoshu.png', size=(0.168, 0.180, 0.024), bitten=False, parent=hero_toast_ctrl, col=col_props)
    toast_bitten = make_memory_bread_slice('HeroToast_Bitten', 'toast_gaoshu.png', size=(0.168, 0.180, 0.024), bitten=True, parent=hero_toast_ctrl, col=col_props)

    # Tiny golden bread crumbs for the bite moment!
    m_crumb_p = make_mat('BreadCrumb', '#EED4A4', roughness=0.8)
    crumbs = []
    for ci in range(7):
        cr = make_sphere(f'Crumb_{ci}', 0.007 + (ci % 3) * 0.003, scale=(1.2, 0.9, 0.7), loc=(0, -0.05, 1.25), mat=m_crumb_p, col=col_fx)
        cr.hide_render = True
        cr.hide_viewport = True
        crumbs.append(cr)

    # 3D Glowing Holographic Calculus Formula for Shot 01 Beat 3 ('诶，真记住了？！')
    m_holo = make_image_mat('Mat_HoloFormula', 'holo_formula.png', roughness=0.1, emission_strength=4.8, alpha_blend=True)
    holo_plane = make_uv_plane(
        'HoloFormulaBanner', 0.88, 0.28, m_holo,
        loc=(0.0, -0.14, 1.56), rot=(math.pi / 2, 0, 0),
        col=col_fx, shadow=False,
    )
    holo_plane.hide_render = True
    holo_plane.hide_viewport = True

    # Smooth Blind-Box Xiaojiu Protagonist seated naturally at the desk facing -Y!
    xiaojiu = create_xiaojiu_ep03('Xiaojiu', col=col_char)
    xiaojiu['root'].location = (0.0, 0.29, 0.0)
    seated_base = {
        'pelvis_loc': (0.0, 0.0, 0.54),
        'pelvis': (0, 0, 0),
        'torso': (-5, 0, 0),
        'chest': (-3, 0, 0),
        'neck': (5, 0, 0),
        'head': (8, 0, 0),
        'hip_L': (-85, 0, 6), 'knee_L': (85, 0, 0), 'foot_L': (0, 0, 0),
        'hip_R': (-85, 0, -6), 'knee_R': (85, 0, 0), 'foot_R': (0, 0, 0),
        'shoulder_L': (-26, 12, -16), 'elbow_L': (-24, 0, 18), 'hand_L': (8, 0, 0),
        'shoulder_R': (-30, -10, 16), 'elbow_R': (-28, 0, -18), 'hand_R': (8, 0, 0),
    }
    apply_body_pose(xiaojiu, seated_base, frame=1)
    set_face_ep03(xiaojiu, frame=1, mouth='deadpan', eye_squint_z=0.86, brow_L=(0.0, 0.0), brow_R=(0.0, 0.0))

    lights = setup_dorm_lighting(col=col_lights)

    return {
        'scene': scene,
        'xiaojiu': xiaojiu,
        'open_book': open_book,
        'clock': clock,
        'lamp': lamp,
        'cola': cola,
        'plate': plate_root,
        'tower_L': tower_L,
        'tower_R': tower_R,
        'hero_toast_ctrl': hero_toast_ctrl,
        'toast_blank': toast_blank,
        'toast_printed': toast_printed,
        'toast_bitten': toast_bitten,
        'crumbs': crumbs,
        'holo_plane': holo_plane,
        'lights': lights,
    }


if __name__ == '__main__':
    from b_utils import make_camera
    handles = build_dorm_study_scene(samples=24)
    scene = handles['scene']
    # Show printed toast cleanly on top of left page for scene check still!
    for ch in handles['toast_blank'].children_recursive:
        ch.hide_render = True
    for ch in handles['toast_bitten'].children_recursive:
        ch.hide_render = True
    handles['hero_toast_ctrl'].location = (-0.09, -0.22, 0.895)
    handles['hero_toast_ctrl'].rotation_euler = (math.radians(-14), math.radians(8), math.radians(-10))

    blend_out = Path(__file__).resolve().parent.parent / 'blends' / 'ep03_scene_dorm_base.blend'
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_out))
    print(f'[scene_dorm_study] Saved base scene -> {blend_out}')

    # Render 2 fast scene verification stills (9:16 portrait hero + close desk hero)
    cam = make_camera('CheckCam', lens=42.0, fstop=2.8, dof=True)
    scene.camera = cam
    out_dir = Path(__file__).resolve().parent.parent / 'renders' / 'scene_check'
    out_dir.mkdir(parents=True, exist_ok=True)
    scene.render.resolution_x = 720
    scene.render.resolution_y = 1280
    scene.eevee.taa_render_samples = 20

    # Still 1: Establishing Portrait (showing Xiaojiu, desk, open Gaoshu book, clock, book towers, calendar & midnight window!)
    cam.location = (0.08, -2.05, 1.48)
    cam.data.lens = 36.0
    aim_object_at(cam, Vector((0.0, 0.10, 1.24)))
    cam.data.dof.focus_distance = (cam.location - Vector((0.0, 0.05, 1.35))).length
    scene.render.filepath = str(out_dir / 'still_01_dorm_establishing.png')
    bpy.ops.render.render(write_still=True)

    # Still 2: Hero Desk Macro (showing open 《高等数学》 book, printed Memory Bread, glowing 00:59:59 clock & lamp!)
    cam.location = (0.14, -1.08, 1.38)
    cam.data.lens = 45.0
    aim_object_at(cam, Vector((-0.06, -0.24, 0.90)))
    cam.data.dof.focus_distance = (cam.location - Vector((-0.06, -0.24, 0.90))).length
    scene.render.filepath = str(out_dir / 'still_02_desk_macro.png')
    bpy.ops.render.render(write_still=True)
    print('[scene_dorm_study] Rendered 2 scene check stills!')
