"""Pixar-Grade Sunny College Dorm 404 + Connected Glossy Tiled Bathroom World (Act 1).

Features:
- Connected sunlit Dorm 404 (Y: +1.25 .. -4.60) + open Bathroom doorway (Y: +1.25 .. +2.35) with Q-version toilet glimpse!
- Glossy procedural porcelain dorm floor tiles with crisp grout seams & specular reflections (reflects cyan leg lightning & glowing phone!)
- Rich storytelling props: Dorm loft bed + ladder + coral blanket, glowing study desk lamp + laptop + books, sunlit window with blinds,
  wardrobe, potted succulent, basketball, woven floor mat, and readable '404 寝室公约' wall poster ('2. 蹲坑别带手机' Easter egg!)
- 5-Screen Swappable High-Res Glowing 3D Smartphone (`s0..s4`, each with '5G' + red '1%' battery!)
- Dynamic `LegZapLight` + 3D Floor Impact Spark Burst for knee-slam & x16 shock climax!
"""
import math
from pathlib import Path
import bpy
import bmesh
from b_utils import (
    hex_to_rgba,
    make_mat,
    make_empty,
    make_rbox,
    make_sphere,
    make_cylinder,
    make_capsule,
    make_torus_arc,
    add_light,
    aim_object_at,
    link_obj,
)

ROOT = Path(__file__).resolve().parent.parent
TEX_DIR = ROOT / 'frames' / 'textures_act1'


def _make_tile_mat(name, tile_hex, grout_hex, scale=3.0, roughness=0.14, coat=0.72, bump_str=0.16, tile_w=0.5, tile_h=0.5):
    mat = bpy.data.materials.new(name)
    nt = mat.node_tree
    nodes, links = nt.nodes, nt.links
    bsdf = nodes.get('Principled BSDF')

    tc = nodes.new('ShaderNodeTexCoord')
    brick = nodes.new('ShaderNodeTexBrick')
    brick.offset = 0.0
    brick.inputs['Scale'].default_value = scale
    brick.inputs['Mortar Size'].default_value = 0.018
    brick.inputs['Mortar Smooth'].default_value = 0.14
    brick.inputs['Brick Width'].default_value = tile_w
    brick.inputs['Row Height'].default_value = tile_h
    c1 = hex_to_rgba(tile_hex, 1.0)
    brick.inputs['Color1'].default_value = c1
    brick.inputs['Color2'].default_value = (max(0.0, c1[0] * 0.95), max(0.0, c1[1] * 0.96), min(1.0, c1[2] * 1.01), 1.0)
    brick.inputs['Mortar'].default_value = hex_to_rgba(grout_hex, 1.0)
    links.new(tc.outputs['Object'], brick.inputs['Vector'])
    links.new(brick.outputs['Color'], bsdf.inputs['Base Color'])

    rmap = nodes.new('ShaderNodeMapRange')
    rmap.inputs['To Min'].default_value = roughness
    rmap.inputs['To Max'].default_value = 0.80
    links.new(brick.outputs['Fac'], rmap.inputs['Value'])
    links.new(rmap.outputs['Result'], bsdf.inputs['Roughness'])

    bump = nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = bump_str
    bump.inputs['Distance'].default_value = 0.012
    links.new(brick.outputs['Fac'], bump.inputs['Height'])
    links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])

    bsdf.inputs['Coat Weight'].default_value = coat
    bsdf.inputs['Coat Roughness'].default_value = 0.07
    return mat


def _make_emissive_img_mat(name, img_path, emission_strength=2.2, roughness=0.08):
    mat = bpy.data.materials.new(name)
    nt = mat.node_tree
    nodes, links = nt.nodes, nt.links
    bsdf = nodes.get('Principled BSDF')
    tex = nodes.new('ShaderNodeTexImage')
    tex.image = bpy.data.images.load(str(img_path))
    links.new(tex.outputs['Color'], bsdf.inputs['Base Color'])
    links.new(tex.outputs['Color'], bsdf.inputs['Emission Color'])
    bsdf.inputs['Emission Strength'].default_value = emission_strength
    bsdf.inputs['Roughness'].default_value = roughness
    bsdf.inputs['Coat Weight'].default_value = 0.85
    return mat


def _make_uv_plane(name, w, h, loc, rot, mat, parent, col):
    bm = bmesh.new()
    v0 = bm.verts.new((-w * 0.5, -h * 0.5, 0))
    v1 = bm.verts.new((w * 0.5, -h * 0.5, 0))
    v2 = bm.verts.new((w * 0.5, h * 0.5, 0))
    v3 = bm.verts.new((-w * 0.5, h * 0.5, 0))
    f = bm.faces.new((v0, v1, v2, v3))
    uv_layer = bm.loops.layers.uv.new('UVMap')
    for loop, uv in zip(f.loops, [(0, 0), (1, 0), (1, 1), (0, 1)]):
        loop[uv_layer].uv = uv
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc
    obj.rotation_euler = rot
    obj.data.materials.append(mat)
    link_obj(obj, col)
    obj.parent = parent
    return obj


def create_hero_phone_v2(name='HeroPhoneV2', col=None):
    """5-screen glowing 3D smartphone (screen faces +Y in local space; rot_x=-90 deg lays it flat screen-UP on floor!)."""
    root = make_empty(f'{name}_root', (0, 0, 0), col=col)
    m_case = make_mat(f'{name}_case', '#1E293B', roughness=0.22, metallic=0.55, coat=0.45)
    m_rim = make_mat(f'{name}_rim', '#38BDF8', roughness=0.25, metallic=0.35, coat=0.5)
    m_cam = make_mat(f'{name}_cam', '#090D16', roughness=0.06, metallic=0.85, coat=0.95)

    # Sleek slightly larger Pixar-readable phone body (width=0.145, thickness=0.018, height=0.258)
    make_rbox(f'{name}_body', (0.146, 0.018, 0.258), bevel=0.008, loc=(0, 0, 0), mat=m_case, parent=root, col=col)
    make_rbox(f'{name}_bumper', (0.150, 0.012, 0.262), bevel=0.006, loc=(0, -0.001, 0), mat=m_rim, parent=root, col=col)
    make_rbox(f'{name}_cam_bump', (0.056, 0.008, 0.062), bevel=0.004, loc=(0.032, -0.011, 0.075), mat=m_cam, parent=root, col=col)

    screens = {}
    for key in ('s0', 's1', 's2', 's3', 's4', 's5', 's6', 'next'):
        img_p = TEX_DIR / f'phone_{key}.png'
        if not img_p.exists():
            continue
        ms = _make_emissive_img_mat(f'{name}_scr_{key}', img_p, emission_strength=2.55)
        scr = _make_uv_plane(
            f'{name}_screen_{key}',
            0.132, 0.240,
            loc=(0, 0.0108, 0),
            rot=(math.pi / 2, 0, math.pi),
            mat=ms,
            parent=root,
            col=col,
        )
        scr.visible_shadow = False
        screens[key] = scr

    # Bright cyan-white screen bounce light illuminating face & dorm floor (no shadow buffer bloat!)
    phone_glow = add_light(f'{name}_glow', 'POINT', energy=9.5, color='#7DD3FC', loc=(0, 0.095, 0), size=0.14, col=col)
    phone_glow.data.use_shadow = False
    phone_glow.parent = root
    return {'root': root, 'screens': screens, 'glow': phone_glow}


def create_floor_impact_fx(col):
    """3D glowing electric-cyan needle-spark burst + hollow shockwave ring (zero solid white pancake!)."""
    root = make_empty('ImpactSparkFX', (0, 0, 0.04), col=col)
    m_spark = make_mat('ImpactCyanSpark', '#0EA5E9', roughness=0.08, emission='#0284C7', emission_strength=9.5)
    m_ring = make_mat('ImpactCyanRing', '#38BDF8', roughness=0.1, emission='#38BDF8', emission_strength=7.5)
    spokes = []
    for i in range(10):
        ang = i * (2.0 * math.pi / 10.0)
        sp = make_cylinder(
            f'ImpSpoke_{i}', 0.012, 0.002, 0.22 + 0.06 * (i % 2),
            loc=(math.cos(ang) * 0.24, math.sin(ang) * 0.24, 0.06),
            rot=(math.radians(66) * math.sin(ang), -math.radians(66) * math.cos(ang), 0),
            mat=m_spark, parent=root, col=col,
        )
        sp.visible_shadow = False
        spokes.append(sp)
    ring = make_torus_arc('ImpShockRing', major_r=0.38, minor_r=0.016, arc_start=0.0, arc_end=math.pi * 2.0, major_seg=32, loc=(0, 0, 0.02), mat=m_ring, parent=root, col=col)
    ring.visible_shadow = False
    return {'root': root, 'spokes': spokes, 'ring': ring}


def build_dorm_act1_world(col):
    """Build rich sunlit College Dorm 404 + connected Bathroom doorway!"""
    root = make_empty('Dorm404World', (0, 0, 0), col=col)

    # Materials
    m_dorm_floor = _make_tile_mat('DormPorcelainFloor', '#E5DCCB', '#94A3B8', scale=2.2, roughness=0.13, coat=0.76, bump_str=0.14, tile_w=0.52, tile_h=0.52)
    m_bath_floor = _make_tile_mat('BathFloorTile', '#CBD5E1', '#64748B', scale=3.2, roughness=0.15, coat=0.70, bump_str=0.18, tile_w=0.45, tile_h=0.45)
    m_bath_wall = _make_tile_mat('BathWallTile', '#E0F2FE', '#94A3B8', scale=3.8, roughness=0.18, coat=0.55, bump_str=0.20, tile_w=0.62, tile_h=0.30)
    m_wall_cream = make_mat('DormWallCream', '#F4EFE6', roughness=0.62)
    m_wall_blue = make_mat('DormWainscotBlue', '#CFE3F5', roughness=0.52, coat=0.08)
    m_wood_oak = make_mat('WarmOakWood', '#C88D55', roughness=0.38, coat=0.22)
    m_wood_dark = make_mat('WalnutWood', '#7C4D2B', roughness=0.42, coat=0.18)
    m_steel = make_mat('BedSteelNavy', '#334155', roughness=0.28, metallic=0.72)
    m_chrome = make_mat('BrushedChrome', '#E2E8F0', roughness=0.14, metallic=0.92)
    m_brass = make_mat('DoorBrass', '#F59E0B', roughness=0.22, metallic=0.88)
    m_porcelain = make_mat('GlossPorcelain', '#F8FAFC', roughness=0.08, coat=0.95)
    m_blanket = make_mat('CozyBlanketCoral', '#FB7185', roughness=0.82)
    m_sheet = make_mat('BedSheetCream', '#FEF9C3', roughness=0.78)
    m_pillow = make_mat('PillowSky', '#7DD3FC', roughness=0.80)
    m_rug = make_mat('MintDormRug', '#99F6E4', roughness=0.88)
    m_rug_trim = make_mat('RugTrimTeal', '#14B8A6', roughness=0.85)
    m_desk_lamp = make_mat('DeskLampShade', '#FACC15', roughness=0.32, coat=0.35)
    m_lamp_bulb = make_mat('WarmBulbGlow', '#FEF3C7', roughness=0.1, emission='#FDE68A', emission_strength=9.0)
    m_laptop_scr = make_mat('LaptopGlow', '#38BDF8', roughness=0.1, emission='#7DD3FC', emission_strength=2.8)
    m_sky_win = make_mat('SunnyWindowSky', '#FEF9C3', roughness=0.1, emission='#FEF3C7', emission_strength=5.2)
    m_bball = make_mat('BasketballOrange', '#EA580C', roughness=0.58)
    m_plant = make_mat('SucculentGreen', '#22C55E', roughness=0.48, coat=0.15)
    m_pot = make_mat('TerracottaPot', '#D97706', roughness=0.65)
    m_book_r = make_mat('BookRed', '#EF4444', roughness=0.52)
    m_book_b = make_mat('BookBlue', '#2563EB', roughness=0.52)
    m_book_y = make_mat('BookYellow', '#EAB308', roughness=0.52)
    m_ceil_lamp = make_mat('CeilPanelGlow', '#FFFBEB', roughness=0.1, emission='#FEF3C7', emission_strength=5.5)

    # ===== 1. DORM FLOOR & CEILING (X: -2.25..2.25, Y: -4.75..+1.30) =====
    make_rbox('DormFloor', (4.6, 6.2, 0.16), bevel=0.01, loc=(0, -1.75, -0.08), mat=m_dorm_floor, parent=root, col=col)
    make_rbox('DormCeil', (4.6, 7.6, 0.16), bevel=0.01, loc=(0, -1.0, 3.08), mat=m_porcelain, parent=root, col=col)
    # Ceiling LED panel
    cl = make_rbox('DormCeilLamp', (1.10, 0.55, 0.04), bevel=0.012, loc=(0, -1.5, 2.98), mat=m_ceil_lamp, parent=root, col=col)
    cl.visible_shadow = False

    # ===== 2. CONNECTED BATHROOM ALCOVE BEHIND DOORWAY (Y: +1.30 .. +2.55) =====
    make_rbox('BathFloor', (2.6, 1.4, 0.16), bevel=0.01, loc=(0, 1.92, -0.075), mat=m_bath_floor, parent=root, col=col)
    make_rbox('BathBackWall', (2.6, 0.14, 3.1), bevel=0.01, loc=(0, 2.55, 1.50), mat=m_bath_wall, parent=root, col=col)
    for sx in (-1, 1):
        make_rbox(f'BathSideWall_{sx}', (0.14, 1.4, 3.1), bevel=0.01, loc=(sx * 1.25, 1.92, 1.50), mat=m_bath_wall, parent=root, col=col)
    # Clean Q-version white ceramic toilet glimpsed inside bathroom behind open door!
    toilet = make_empty('BathToiletBg', (0.12, 2.12, 0), parent=root, col=col)
    make_cylinder('BgToiletBase', 0.20, 0.23, 0.36, loc=(0, -0.04, 0.18), mat=m_porcelain, parent=toilet, col=col)
    make_rbox('BgToiletSeat', (0.46, 0.52, 0.09), bevel=0.04, loc=(0, -0.06, 0.40), mat=m_porcelain, parent=toilet, col=col)
    make_rbox('BgToiletTank', (0.48, 0.22, 0.50), bevel=0.05, loc=(0, 0.22, 0.68), mat=m_porcelain, parent=toilet, col=col)
    # Warm bathroom ceiling glow spilling through open doorway
    bath_l = add_light('BathSpillLight', 'AREA', energy=75.0, color='#E0F2FE', loc=(0.0, 1.95, 2.65), size=0.95, col=col)
    bath_l.data.use_shadow = False

    # ===== 3. PARTITION WALL AT Y=+1.25 WITH OPEN DOORWAY (X=-0.54..+0.54, Z=0..2.18) =====
    # Left & Right partition panels + header above doorway
    make_rbox('PartWallL', (1.72, 0.16, 3.1), bevel=0.01, loc=(-1.40, 1.25, 1.50), mat=m_wall_cream, parent=root, col=col)
    make_rbox('PartWallR', (1.72, 0.16, 3.1), bevel=0.01, loc=(1.40, 1.25, 1.50), mat=m_wall_cream, parent=root, col=col)
    make_rbox('PartWallTop', (1.16, 0.16, 0.92), bevel=0.01, loc=(0.0, 1.25, 2.64), mat=m_wall_cream, parent=root, col=col)
    # Lower sky-blue wainscoting + warm wood chair rail + protruding dark oak baseboard (ZERO coplanar Z-fighting!)
    for sx in (-1, 1):
        make_rbox(f'PartWain_{sx}', (1.68, 0.036, 1.05), bevel=0.008, loc=(sx * 1.40, 1.154, 0.525), mat=m_wall_blue, parent=root, col=col)
        make_rbox(f'PartRail_{sx}', (1.70, 0.055, 0.052), bevel=0.010, loc=(sx * 1.40, 1.132, 1.06), mat=m_wood_oak, parent=root, col=col)
        make_rbox(f'BaseboardP_{sx}', (1.70, 0.032, 0.115), bevel=0.007, loc=(sx * 1.40, 1.120, 0.058), mat=m_wood_dark, parent=root, col=col)
    # Oak doorframe + threshold strip
    make_rbox('DoorFrameL', (0.08, 0.22, 2.22), bevel=0.015, loc=(-0.54, 1.25, 1.11), mat=m_wood_oak, parent=root, col=col)
    make_rbox('DoorFrameR', (0.08, 0.22, 2.22), bevel=0.015, loc=(0.54, 1.25, 1.11), mat=m_wood_oak, parent=root, col=col)
    make_rbox('DoorFrameTop', (1.18, 0.22, 0.09), bevel=0.015, loc=(0.0, 1.25, 2.20), mat=m_wood_oak, parent=root, col=col)
    make_rbox('DoorThreshold', (1.06, 0.18, 0.022), bevel=0.006, loc=(0.0, 1.25, 0.011), mat=m_wood_dark, parent=root, col=col)
    # Open Bathroom Door swung inward-left (hinged at X=-0.50, Y=1.28)
    door_piv = make_empty('BathDoorPiv', (-0.50, 1.28, 0.0), rot=(0, 0, math.radians(62)), parent=root, col=col)
    make_rbox('BathDoorLeaf', (0.98, 0.055, 2.12), bevel=0.014, loc=(0.49, 0, 1.07), mat=m_wood_oak, parent=door_piv, col=col)
    make_rbox('BathDoorGlass', (0.48, 0.062, 0.62), bevel=0.012, loc=(0.52, 0, 1.56), mat=m_bath_wall, parent=door_piv, col=col)
    make_sphere('DoorKnobA', 0.036, loc=(0.86, -0.05, 1.02), mat=m_brass, parent=door_piv, col=col)
    make_sphere('DoorKnobB', 0.036, loc=(0.86, 0.05, 1.02), mat=m_brass, parent=door_piv, col=col)

    # Readable '404 寝室公约' Poster right beside bathroom door (clean Y clearance, zero Z-fighting!)
    poster_p = TEX_DIR / 'poster_404.png'
    if poster_p.exists():
        m_poster = _make_emissive_img_mat('Poster404Mat', poster_p, emission_strength=0.18, roughness=0.45)
        make_rbox('PosterFrame', (0.48, 0.026, 0.62), bevel=0.008, loc=(0.98, 1.152, 1.62), mat=m_wood_dark, parent=root, col=col)
        _make_uv_plane('PosterArt', 0.43, 0.56, loc=(0.98, 1.132, 1.62), rot=(math.pi / 2, 0, 0), mat=m_poster, parent=root, col=col)
    # Light switch box on left of door
    make_rbox('LightSwitch', (0.09, 0.022, 0.09), bevel=0.005, loc=(-0.74, 1.15, 1.28), mat=m_porcelain, parent=root, col=col)

    # ===== 4. LEFT & RIGHT DORM SIDE WALLS & FAR FRONT WALL (Y = -4.65) =====
    make_rbox('RightDormWall', (0.16, 6.2, 3.1), bevel=0.01, loc=(2.20, -1.75, 1.50), mat=m_wall_cream, parent=root, col=col)
    make_rbox('RightWain', (0.04, 6.0, 1.05), bevel=0.008, loc=(2.10, -1.75, 0.52), mat=m_wall_blue, parent=root, col=col)
    make_rbox('RightRail', (0.06, 6.0, 0.05), bevel=0.01, loc=(2.09, -1.75, 1.06), mat=m_wood_oak, parent=root, col=col)

    # Left wall with sunny window cutout (window opening Y = -2.40..-0.90, Z = 0.95..2.35)
    make_rbox('LeftWallBack', (0.16, 2.25, 3.1), bevel=0.01, loc=(-2.20, 0.22, 1.50), mat=m_wall_cream, parent=root, col=col)
    make_rbox('LeftWallFront', (0.16, 2.40, 3.1), bevel=0.01, loc=(-2.20, -3.60, 1.50), mat=m_wall_cream, parent=root, col=col)
    make_rbox('LeftWallBelowWin', (0.16, 1.60, 0.96), bevel=0.01, loc=(-2.20, -1.65, 0.48), mat=m_wall_blue, parent=root, col=col)
    make_rbox('LeftWallAboveWin', (0.16, 1.60, 0.78), bevel=0.01, loc=(-2.20, -1.65, 2.74), mat=m_wall_cream, parent=root, col=col)
    # Sunlit Window Frame + Glowing Afternoon Sky Pane + Blinds slats!
    make_rbox('WinSill', (0.24, 1.62, 0.055), bevel=0.01, loc=(-2.12, -1.65, 0.96), mat=m_wood_oak, parent=root, col=col)
    win_sky = make_rbox('WinSkyPane', (0.04, 1.52, 1.38), bevel=0.005, loc=(-2.28, -1.65, 1.66), mat=m_sky_win, parent=root, col=col)
    win_sky.visible_shadow = False
    make_rbox('WinMullionV', (0.06, 0.05, 1.40), bevel=0.008, loc=(-2.16, -1.65, 1.66), mat=m_porcelain, parent=root, col=col)
    for bi in range(4):
        make_rbox(f'WinBlind_{bi}', (0.04, 1.48, 0.032), bevel=0.004, loc=(-2.14, -1.65, 2.26 - bi * 0.11), rot=(0, 0.28, 0), mat=m_porcelain, parent=root, col=col)

    # Far Front Wall (Y = -4.65) with dorm exit door & 404 plaque
    make_rbox('FarFrontWall', (4.6, 0.16, 3.1), bevel=0.01, loc=(0, -4.65, 1.50), mat=m_wall_cream, parent=root, col=col)
    make_rbox('FarExitDoor', (1.02, 0.08, 2.16), bevel=0.016, loc=(0, -4.55, 1.08), mat=m_wood_dark, parent=root, col=col)
    make_sphere('FarDoorKnob', 0.036, loc=(0.38, -4.49, 1.02), mat=m_brass, parent=root, col=col)

    # ===== 5. RIGHT SIDE HERO PROP: COLLEGE DORM LOFT BED + STUDY DESK (X=+1.35..+2.08, Y=-0.35..-2.65) =====
    bed = make_empty('DormLoftBed', (1.58, -1.48, 0.0), parent=root, col=col)
    # 4 vertical steel posts
    for px in (-0.44, 0.44):
        for py in (-1.05, 1.05):
            make_rbox(f'BedPost_{px}_{py}', (0.065, 0.065, 2.28), bevel=0.012, loc=(px, py, 1.14), mat=m_steel, parent=bed, col=col)
    # Upper bunk mattress, coral blanket, sky pillow, safety rail
    make_rbox('BedFrameTop', (0.96, 2.16, 0.09), bevel=0.018, loc=(0, 0, 1.68), mat=m_steel, parent=bed, col=col)
    make_rbox('BedMattress', (0.90, 2.04, 0.14), bevel=0.045, loc=(0, 0, 1.79), mat=m_sheet, parent=bed, col=col)
    make_rbox('BedBlanket', (0.92, 1.38, 0.13), bevel=0.055, loc=(-0.02, -0.22, 1.88), mat=m_blanket, parent=bed, col=col)
    make_rbox('BedPillow', (0.62, 0.36, 0.16), bevel=0.065, loc=(0, 0.72, 1.92), mat=m_pillow, parent=bed, col=col)
    make_rbox('BedGuardRail', (0.04, 1.38, 0.24), bevel=0.012, loc=(-0.45, -0.10, 1.98), mat=m_steel, parent=bed, col=col)
    # Ladder rungs on front-left side
    for ri in range(5):
        make_rbox(f'LadderRung_{ri}', (0.04, 0.38, 0.036), bevel=0.008, loc=(-0.46, 0.78, 0.35 + ri * 0.31), mat=m_wood_oak, parent=bed, col=col)
    # Study desk underneath loft bed (Z = 0.76)
    make_rbox('StudyDeskTop', (0.86, 1.56, 0.055), bevel=0.014, loc=(0.02, -0.18, 0.76), mat=m_wood_oak, parent=bed, col=col)
    make_rbox('DeskShelf', (0.28, 1.52, 0.04), bevel=0.01, loc=(0.30, -0.18, 1.18), mat=m_wood_oak, parent=bed, col=col)
    # Glowing Pixar Study Lamp on desk!
    make_cylinder('LampBase', 0.085, 0.095, 0.03, loc=(0.12, 0.36, 0.80), mat=m_steel, parent=bed, col=col)
    make_cylinder('LampArm', 0.014, 0.014, 0.36, loc=(0.16, 0.36, 0.98), rot=(0, -0.22, 0), mat=m_steel, parent=bed, col=col)
    make_cylinder('LampShade', 0.045, 0.115, 0.14, loc=(0.04, 0.36, 1.14), rot=(0, 0.45, 0), mat=m_desk_lamp, parent=bed, col=col)
    lb = make_sphere('LampBulb', 0.038, loc=(0.03, 0.36, 1.10), mat=m_lamp_bulb, parent=bed, col=col)
    lb.visible_shadow = False
    # Open glowing laptop + stacked colorful books on desk
    make_rbox('LaptopBase', (0.26, 0.34, 0.018), bevel=0.005, loc=(-0.06, -0.22, 0.80), mat=m_chrome, parent=bed, col=col)
    make_rbox('LaptopLid', (0.016, 0.34, 0.22), bevel=0.005, loc=(0.08, -0.22, 0.90), rot=(0, -0.22, 0), mat=m_steel, parent=bed, col=col)
    ls = make_rbox('LaptopScreen', (0.008, 0.30, 0.19), bevel=0.002, loc=(0.068, -0.22, 0.90), rot=(0, -0.22, 0), mat=m_laptop_scr, parent=bed, col=col)
    ls.visible_shadow = False
    for bi, (bm_mat, bh, by) in enumerate([(m_book_r, 0.045, -0.68), (m_book_b, 0.042, -0.66), (m_book_y, 0.038, -0.67)]):
        make_rbox(f'DeskBook_{bi}', (0.22, 0.28, bh), bevel=0.008, loc=(0.04, by, 0.81 + bi * 0.043), rot=(0, 0, bi * 0.08), mat=bm_mat, parent=bed, col=col)
    # Dorm desk chair tucked slightly out
    make_rbox('ChairSeat', (0.42, 0.42, 0.055), bevel=0.02, loc=(-0.48, -0.25, 0.45), mat=m_wood_oak, parent=bed, col=col)
    make_rbox('ChairBack', (0.05, 0.38, 0.36), bevel=0.016, loc=(-0.67, -0.25, 0.65), mat=m_wood_oak, parent=bed, col=col)
    for cx in (-0.64, -0.32):
        for cy in (-0.42, -0.08):
            make_cylinder(f'ChairLeg_{cx}_{cy}', 0.018, 0.018, 0.44, loc=(cx, cy, 0.22), mat=m_steel, parent=bed, col=col)

    # ===== 6. LEFT SIDE PROPS: WARDROBE, POTTED PLANT, BASKETBALL, COZY FLOOR RUG =====
    # Dorm wooden locker/wardrobe near back-left corner
    make_rbox('Wardrobe', (0.64, 0.92, 1.98), bevel=0.025, loc=(-1.78, 0.48, 0.99), mat=m_wood_oak, parent=root, col=col)
    make_rbox('WardrobeDoorSeam', (0.015, 0.015, 1.88), bevel=0.003, loc=(-1.45, 0.48, 0.99), mat=m_wood_dark, parent=root, col=col)
    # Potted plant on mini stool near window
    make_cylinder('PlantStool', 0.18, 0.16, 0.38, loc=(-1.72, -1.55, 0.19), mat=m_wood_oak, parent=root, col=col)
    make_cylinder('PlantPot', 0.13, 0.10, 0.20, loc=(-1.72, -1.55, 0.48), mat=m_pot, parent=root, col=col)
    for pi in range(5):
        ang = pi * (2.0 * math.pi / 5.0)
        make_sphere(f'PlantLeaf_{pi}', 0.095, scale=(1.1, 0.65, 1.35), loc=(-1.72 + math.cos(ang)*0.07, -1.55 + math.sin(ang)*0.07, 0.64), rot=(0.3*math.sin(ang), -0.3*math.cos(ang), ang), mat=m_plant, parent=root, col=col)
    # Bright orange basketball sitting casually on left dorm floor (great depth prop in S02 & S04!)
    make_sphere('DormBasketball', 0.14, loc=(-1.50, -2.55, 0.14), mat=m_bball, parent=root, col=col)
    # Cozy mint woven dorm floor rug on the right side (stacked cleanly above floor, zero Z-fighting!)
    make_rbox('DormRug', (1.15, 1.75, 0.012), bevel=0.005, loc=(0.82, -1.55, 0.008), mat=m_rug, parent=root, col=col)
    make_rbox('DormRugBorder', (1.03, 1.63, 0.008), bevel=0.003, loc=(0.82, -1.55, 0.015), mat=m_rug_trim, parent=root, col=col)

    # ===== 7. CINEMA STUDIO LIGHTING (GOLDEN SUNBEAM KEY + COOL SKY FILL + CRISP RIM + LIVE ELECTRIC ZAP!) =====
    sun_key = add_light('DormSunKey', 'AREA', energy=250.0, color='#FFF0D4', loc=(-1.95, -1.55, 2.15), size=1.40, col=col)
    aim_object_at(sun_key, (0.20, -1.05, 0.55))

    ceil_fill = add_light('DormCeilFill', 'AREA', energy=115.0, color='#E0F2FE', loc=(0.35, -1.20, 2.85), size=1.85, col=col)
    ceil_fill.data.use_shadow = False
    aim_object_at(ceil_fill, (0.0, -0.95, 0.65))

    rim_back = add_light('DormRimBack', 'AREA', energy=95.0, color='#BAE6FD', loc=(0.25, 0.95, 2.35), size=1.15, col=col)
    aim_object_at(rim_back, (0.0, -0.85, 0.85))

    desk_glow = add_light('DeskLampLight', 'POINT', energy=22.0, color='#FDE68A', loc=(1.50, -1.12, 1.05), size=0.14, col=col)
    desk_glow.data.use_shadow = False

    # Front soft bounce so S04 floor-level face shot has gorgeous Pixar sculpting!
    front_fill = add_light('DormFrontBounce', 'AREA', energy=72.0, color='#FFF7ED', loc=(-0.25, -3.55, 1.15), size=1.35, col=col)
    front_fill.data.use_shadow = False
    aim_object_at(front_fill, (0.0, -1.45, 0.50))

    # Dynamic Electric Leg Zap Point Light (flares up vividly on x2/x4/x8/x16 zaps!)
    leg_zap_light = add_light('LegZapLight', 'POINT', energy=0.0, color='#0EA5E9', loc=(0.0, -0.5, 0.35), size=0.18, col=col)
    leg_zap_light.data.use_shadow = False

    return {
        'root': root,
        'sun_key': sun_key,
        'leg_zap_light': leg_zap_light,
        'desk_glow': desk_glow,
    }
