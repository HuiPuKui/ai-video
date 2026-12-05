"""Studio-Grade Glossy Tiled Dorm Bathroom World + Glowing 3D Smartphone UI + Holy-Grail Toilet Paper Corridor.

Zero flat plain boxes:
- Procedural ceramic wall tiles & porcelain floor tiles with real Brick mortar seams & Bump normal relief!
- Crisp PIL-rendered smartphone UI screens (01:00 -> 03:00 -> 05:00 '腿麻 ×32!!') mapped onto 3D phone glass!
- Clean, cute Q-version ceramic toilet & tiled stall (100% clean, zero grossness!)
- Dedicated stretchable corridor + glowing spotlight toilet paper roll for cinematic Hitchcock Dolly Zoom!
"""
import math
from pathlib import Path
import bpy
from b_utils import (
    hex_to_rgba,
    make_mat,
    make_empty,
    make_rbox,
    make_sphere,
    make_cylinder,
    make_torus_arc,
    add_light,
    aim_object_at,
    set_smooth,
    link_obj,
)

ROOT = Path(__file__).resolve().parent.parent
TEX_DIR = ROOT / 'frames' / 'textures'
TEX_DIR.mkdir(parents=True, exist_ok=True)
FONT_BOLD = '/System/Library/Fonts/Hiragino Sans GB.ttc'


def _make_tile_mat(name, tile_hex, grout_hex, scale=6.5, roughness=0.16, coat=0.65, bump_str=0.18, tile_w=0.5, tile_h=0.25):
    """Procedural glossy ceramic/porcelain tile material with crisp grout seams & subtle bump."""
    mat = bpy.data.materials.new(name)
    nt = mat.node_tree
    nodes = nt.nodes
    links = nt.links
    bsdf = nodes.get('Principled BSDF')

    tc = nodes.new('ShaderNodeTexCoord')
    brick = nodes.new('ShaderNodeTexBrick')
    brick.offset = 0.0  # Clean modern grid tiles!
    brick.inputs['Scale'].default_value = scale
    brick.inputs['Mortar Size'].default_value = 0.022
    brick.inputs['Mortar Smooth'].default_value = 0.12
    brick.inputs['Brick Width'].default_value = tile_w
    brick.inputs['Row Height'].default_value = tile_h
    brick.inputs['Color1'].default_value = hex_to_rgba(tile_hex, 1.0)
    # Slight warm/cool tonal variation between adjacent tiles for studio realism!
    c1 = hex_to_rgba(tile_hex, 1.0)
    brick.inputs['Color2'].default_value = (max(0.0, c1[0] * 0.94), max(0.0, c1[1] * 0.96), min(1.0, c1[2] * 1.02), 1.0)
    brick.inputs['Mortar'].default_value = hex_to_rgba(grout_hex, 1.0)
    links.new(tc.outputs['Object'], brick.inputs['Vector'])

    links.new(brick.outputs['Color'], bsdf.inputs['Base Color'])

    # Grout is rougher than glossy glazed ceramic tile!
    rmap = nodes.new('ShaderNodeMapRange')
    rmap.inputs['From Min'].default_value = 0.0
    rmap.inputs['From Max'].default_value = 1.0
    rmap.inputs['To Min'].default_value = roughness
    rmap.inputs['To Max'].default_value = 0.82
    links.new(brick.outputs['Fac'], rmap.inputs['Value'])
    links.new(rmap.outputs['Result'], bsdf.inputs['Roughness'])

    bump = nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = bump_str
    bump.inputs['Distance'].default_value = 0.015
    links.new(brick.outputs['Fac'], bump.inputs['Height'])
    links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])

    bsdf.inputs['Coat Weight'].default_value = coat
    bsdf.inputs['Coat Roughness'].default_value = 0.08
    return mat


def _generate_phone_screen_textures():
    """Return paths to pre-rendered crisp 3D smartphone short-video UI screens (01:00 / 03:00 / 05:00)."""
    fnames = ['phone_01.png', 'phone_03.png', 'phone_05.png']
    if all((TEX_DIR / f).exists() for f in fnames):
        return {f: TEX_DIR / f for f in fnames}
    from PIL import Image, ImageDraw, ImageFont
    f_big = ImageFont.truetype(FONT_BOLD, 66, index=2)
    f_med = ImageFont.truetype(FONT_BOLD, 34, index=2)
    f_sm = ImageFont.truetype(FONT_BOLD, 24, index=2)

    specs = [
        ('phone_01.png', '01:00', '腿麻 ×2',  '#0EA5E9', '#38BDF8', '再刷一条就起!'),
        ('phone_03.png', '03:00', '腿麻 ×8',  '#F59E0B', '#FDE047', '真·最后一条!'),
        ('phone_05.png', '05:00', '腿麻 ×32!!', '#EF4444', '#FCA5A5', '哈哈哈太上头了'),
    ]
    paths = {}
    for fname, t_str, mult_str, c_bg, c_acc, cap in specs:
        im = Image.new('RGB', (360, 640), (15, 23, 42))
        dr = ImageDraw.Draw(im)
        # Colorful mock short-video feed gradient card
        for y in range(640):
            u = y / 640.0
            r = int(18 + 38 * (1 - u))
            g = int(28 + 62 * (1 - u))
            b = int(58 + 95 * (1 - u))
            dr.line([(0, y), (360, y)], fill=(r, g, b))
        # Cute mock viral video thumbnail inside phone
        dr.rounded_rectangle((24, 155, 336, 455), radius=26, fill=(30, 41, 59), outline=(148, 163, 184), width=3)
        dr.ellipse((110, 215, 250, 355), fill=(250, 204, 21))
        dr.ellipse((142, 260, 164, 282), fill=(15, 23, 42))
        dr.ellipse((196, 260, 218, 282), fill=(15, 23, 42))
        dr.arc((142, 282, 218, 332), 15, 165, fill=(15, 23, 42), width=7)
        # Right-side heart/comment rail on phone UI
        for hy, col in [(365, (244, 63, 94)), (420, (248, 250, 252)), (475, (250, 204, 21))]:
            dr.ellipse((292, hy, 326, hy + 34), fill=col)
        # Top giant timer banner (SUPER readable in close-up!)
        dr.rounded_rectangle((18, 24, 342, 136), radius=22, fill=c_bg, outline=(255, 255, 255), width=4)
        dr.text((180, 62), t_str, font=f_big, fill=(255, 255, 255), anchor='mm')
        dr.text((180, 114), mult_str, font=f_sm, fill=(255, 255, 255), anchor='mm')
        # Bottom caption bar
        dr.rounded_rectangle((20, 520, 340, 596), radius=18, fill=(10, 15, 28), outline=c_acc, width=3)
        dr.text((180, 558), cap, font=f_med, fill=(255, 255, 255), anchor='mm')
        out_p = TEX_DIR / fname
        im.save(out_p)
        paths[fname] = out_p
    return paths


def _make_emissive_img_mat(name, img_path, emission_strength=2.2):
    mat = bpy.data.materials.new(name)
    nt = mat.node_tree
    nodes = nt.nodes
    links = nt.links
    bsdf = nodes.get('Principled BSDF')
    tex = nodes.new('ShaderNodeTexImage')
    tex.image = bpy.data.images.load(str(img_path))
    links.new(tex.outputs['Color'], bsdf.inputs['Base Color'])
    links.new(tex.outputs['Color'], bsdf.inputs['Emission Color'])
    bsdf.inputs['Emission Strength'].default_value = emission_strength
    bsdf.inputs['Roughness'].default_value = 0.08
    bsdf.inputs['Coat Weight'].default_value = 0.9
    return mat


def _make_uv_plane(name, w, h, loc, rot, mat, parent, col):
    import bmesh
    bm = bmesh.new()
    v0 = bm.verts.new((-w * 0.5, -h * 0.5, 0))
    v1 = bm.verts.new((w * 0.5, -h * 0.5, 0))
    v2 = bm.verts.new((w * 0.5, h * 0.5, 0))
    v3 = bm.verts.new((-w * 0.5, h * 0.5, 0))
    f = bm.faces.new((v0, v1, v2, v3))
    uv_layer = bm.loops.layers.uv.new('UVMap')
    uvs = [(0, 0), (1, 0), (1, 1), (0, 1)]
    for loop, uv in zip(f.loops, uvs):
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


def create_smartphone_prop(name='HeroPhone', col=None):
    """Build detailed glowing 3D smartphone with 3 swappable high-res UI screens!"""
    tex_paths = _generate_phone_screen_textures()
    root = make_empty(f'{name}_root', (0, 0, 0), col=col)
    m_case = make_mat(f'{name}_case', '#1E293B', roughness=0.25, metallic=0.55, coat=0.4)
    m_cam = make_mat(f'{name}_cam', '#090D16', roughness=0.08, metallic=0.85, coat=0.9)

    # Rounded phone chassis facing +Y (so when held in front of Xiaojiu facing -Y, screen faces Xiaojiu!)
    make_rbox(f'{name}_body', (0.145, 0.018, 0.255), bevel=0.008, loc=(0, 0, 0), mat=m_case, parent=root, col=col)
    # Camera island on back (-Y side)
    make_rbox(f'{name}_cam_bump', (0.056, 0.008, 0.062), bevel=0.004, loc=(0.032, -0.011, 0.075), mat=m_cam, parent=root, col=col)

    screens = {}
    for key, fname in (('01', 'phone_01.png'), ('03', 'phone_03.png'), ('05', 'phone_05.png')):
        ms = _make_emissive_img_mat(f'{name}_scr_{key}', tex_paths[fname], emission_strength=2.3)
        # Screen faces +Y (rotated +90 deg around X -> normal points -Y; rotated -90 deg -> normal points +Y!)
        # Actually plane normal is +Z; Rx(-pi/2) maps +Z -> +Y (facing Xiaojiu!)
        # Let's also mirror X cleanly with rot=(-math.pi/2, 0, math.pi) so text reads left-to-right from +Y!
        scr = _make_uv_plane(
            f'{name}_screen_{key}',
            0.130, 0.236,
            loc=(0, 0.0105, 0),
            rot=(math.pi / 2, 0, math.pi),
            mat=ms,
            parent=root,
            col=col,
        )
        scr.visible_shadow = False
        screens[key] = scr

    # Soft cool cyan bounce light coming off the phone screen onto Xiaojiu's face!
    phone_glow = add_light(f'{name}_glow', 'POINT', energy=5.5, color='#7DD3FC', loc=(0, 0.08, 0), size=0.14, col=col)
    phone_glow.parent = root
    return {'root': root, 'screens': screens, 'glow': phone_glow}


def build_bathroom_world(col):
    """Build Pixar-grade Glossy Tiled Dorm Bathroom + Dolly-Zoom Toilet Paper Corridor!"""
    root = make_empty('BathroomWorld', (0, 0, 0), col=col)

    m_wall_tile = _make_tile_mat('WallCeramicTile', '#E8F3F1', '#94A3B8', scale=3.8, roughness=0.18, coat=0.55, bump_str=0.22, tile_w=0.65, tile_h=0.32)
    m_wall_accent = _make_tile_mat('WallAccentTile', '#BAE6FD', '#64748B', scale=3.8, roughness=0.16, coat=0.65, bump_str=0.20, tile_w=0.65, tile_h=0.32)
    m_floor_tile = _make_tile_mat('FloorPorcelainTile', '#CBD5E1', '#475569', scale=2.6, roughness=0.14, coat=0.72, bump_str=0.18, tile_w=0.50, tile_h=0.50)
    m_porcelain = make_mat('GlossPorcelain', '#F8FAFC', roughness=0.08, coat=0.95, coat_roughness=0.05)
    m_chrome = make_mat('BrushedChrome', '#E2E8F0', roughness=0.12, metallic=0.95, coat=0.3)
    m_wood = make_mat('WarmWoodTrim', '#D9A066', roughness=0.45, coat=0.18)
    m_stall = make_mat('StallPanel', '#38BDF8', roughness=0.35, coat=0.25)
    m_paper = make_mat('ToiletPaperWhite', '#FFFFFF', roughness=0.65, emission='#FEF08A', emission_strength=0.95)
    m_paper_core = make_mat('PaperCoreBrown', '#B45309', roughness=0.85)
    m_lamp_glow = make_mat('BathLampGlow', '#FFF7ED', roughness=0.1, emission='#FEF3C7', emission_strength=6.5)
    m_mirror = make_mat('BathMirror', '#E0F2FE', roughness=0.04, metallic=0.92, coat=1.0)
    m_towel = make_mat('MintTowel', '#34D399', roughness=0.82)
    m_bottle = make_mat('ShampooPink', '#F472B6', roughness=0.28, coat=0.45)

    # ===== LONG TILED BATHROOM SHELL (extends deep along -Y for authentic Dolly Zoom corridor!) =====
    # Floor (X: -2.2..2.2, Y: -14.0..2.2)
    make_rbox('BathFloor', (4.4, 16.5, 0.16), bevel=0.01, loc=(0, -5.8, -0.08), mat=m_floor_tile, parent=root, col=col)
    # Ceiling
    make_rbox('BathCeil', (4.4, 16.5, 0.16), bevel=0.01, loc=(0, -5.8, 3.05), mat=m_porcelain, parent=root, col=col)
    # Back wall behind toilet (+Y = 1.45)
    make_rbox('BackWall', (4.4, 0.16, 3.2), bevel=0.01, loc=(0, 1.45, 1.50), mat=m_wall_tile, parent=root, col=col)
    # Decorative sky-blue ceramic tile wainscoting band along back & side walls!
    make_rbox('BackWainscot', (4.35, 0.04, 1.15), bevel=0.008, loc=(0, 1.36, 0.58), mat=m_wall_accent, parent=root, col=col)
    make_rbox('BackTrimBar', (4.36, 0.06, 0.055), bevel=0.01, loc=(0, 1.35, 1.16), mat=m_wood, parent=root, col=col)

    # Left & Right Stall Walls (X = -1.35 and X = +1.35 — cozy bathroom stall framing that stretches in Dolly Zoom!)
    for sx in (-1, 1):
        make_rbox(f'SideWall_{sx}', (0.14, 16.2, 3.2), bevel=0.01, loc=(sx * 1.45, -5.8, 1.50), mat=m_wall_tile, parent=root, col=col)
        make_rbox(f'SideWainscot_{sx}', (0.04, 16.0, 1.15), bevel=0.008, loc=(sx * 1.37, -5.8, 0.58), mat=m_wall_accent, parent=root, col=col)
        make_rbox(f'SideTrim_{sx}', (0.06, 16.0, 0.055), bevel=0.01, loc=(sx * 1.36, -5.8, 1.16), mat=m_wood, parent=root, col=col)

    # Repeating ceiling light panels & chrome wall pipes down the corridor (crucial depth cues for Dolly Zoom!)
    for ci, cy in enumerate([0.1, -2.6, -5.4, -8.2, -11.0]):
        lp = make_rbox(f'CeilLamp_{ci}', (0.85, 0.36, 0.05), bevel=0.015, loc=(0, cy, 2.95), mat=m_lamp_glow, parent=root, col=col)
        lp.visible_shadow = False
        for sx in (-1, 1):
            make_cylinder(f'WallPipe_{ci}_{sx}', 0.032, 0.032, 3.0, loc=(sx * 1.30, cy - 0.8, 1.5), mat=m_chrome, parent=root, col=col)

    # ===== CUTE CLEAN Q-VERSION CERAMIC TOILET (loc = (0, 0.86, 0)) =====
    toilet = make_empty('HeroToilet', (0, 0.86, 0), parent=root, col=col)
    # Pedestal base
    make_cylinder('ToiletBase', 0.22, 0.25, 0.38, segments=24, loc=(0, -0.05, 0.19), mat=m_porcelain, parent=toilet, col=col)
    # Rounded rim/seat (100% clean white porcelain, closed-look sleek seat)
    make_rbox('ToiletSeat', (0.50, 0.56, 0.10), bevel=0.048, segments=4, loc=(0, -0.08, 0.42), mat=m_porcelain, parent=toilet, col=col)
    # Rear ceramic water tank + chrome flush button/handle
    make_rbox('ToiletTank', (0.52, 0.24, 0.52), bevel=0.055, segments=4, loc=(0, 0.25, 0.72), mat=m_porcelain, parent=toilet, col=col)
    make_rbox('ToiletTankLid', (0.56, 0.27, 0.06), bevel=0.024, loc=(0, 0.25, 1.00), mat=m_porcelain, parent=toilet, col=col)
    make_cylinder('FlushBtn', 0.042, 0.042, 0.025, loc=(0, 0.25, 1.04), mat=m_chrome, parent=toilet, col=col)
    make_cylinder('FlushLever', 0.015, 0.012, 0.10, loc=(0.28, 0.22, 0.90), rot=(0, math.pi / 2, 0), mat=m_chrome, parent=toilet, col=col)

    # Background bathroom storytelling props (warm shelf, towel, pink shampoo bottle, sleek wall mirror)
    make_rbox('BackShelf', (0.85, 0.22, 0.04), bevel=0.012, loc=(0, 1.24, 1.48), mat=m_wood, parent=root, col=col)
    make_cylinder('ShampooBtl', 0.055, 0.048, 0.22, loc=(-0.25, 1.22, 1.61), mat=m_bottle, parent=root, col=col)
    make_cylinder('ShampooPump', 0.016, 0.016, 0.06, loc=(-0.25, 1.22, 1.74), mat=m_porcelain, parent=root, col=col)
    make_rbox('TowelRack', (0.04, 0.55, 0.03), bevel=0.01, loc=(-1.28, 0.45, 1.35), mat=m_chrome, parent=root, col=col)
    make_rbox('TowelFold', (0.07, 0.36, 0.42), bevel=0.028, loc=(-1.25, 0.45, 1.18), mat=m_towel, parent=root, col=col)
    make_rbox('WallMirrorFrame', (0.76, 0.04, 0.66), bevel=0.02, loc=(0, 1.34, 2.02), mat=m_wood, parent=root, col=col)
    make_rbox('WallMirrorGlass', (0.68, 0.02, 0.58), bevel=0.008, loc=(0, 1.32, 2.02), mat=m_mirror, parent=root, col=col)

    # ===== HERO HOLY-GRAIL TOILET PAPER ROLL (movable along -Y for absurd Dolly-Zoom abyss!) =====
    paper_grp = make_empty('HolyToiletPaper', (0.0, -1.85, 0.82), parent=root, col=col)
    # Floating wooden mini-pedestal/shelf right in front of the stall door
    make_rbox('PaperShelf', (0.68, 0.34, 0.05), bevel=0.015, loc=(0, 0, -0.14), mat=m_wood, parent=paper_grp, col=col)
    # Glowing crisp white toilet paper roll (rotated 32 deg 3/4 so round brown cardboard tube reads unmistakably!) + soft golden halo!
    m_halo = make_mat('PaperHaloAura', '#FEF08A', roughness=0.2, emission='#FDE047', emission_strength=2.4, alpha=0.11)
    roll_piv = make_empty('PaperRollPiv', (0, 0, 0.0), rot=(0, 0, math.radians(32)), parent=paper_grp, col=col)
    make_cylinder('PaperRoll', 0.125, 0.125, 0.22, segments=28, loc=(0, 0, 0.0), rot=(0, math.pi / 2, 0), mat=m_paper, parent=roll_piv, col=col)
    make_cylinder('PaperCore', 0.048, 0.048, 0.232, segments=20, loc=(0, 0, 0.0), rot=(0, math.pi / 2, 0), mat=m_paper_core, parent=roll_piv, col=col)
    make_rbox('PaperSheet', (0.20, 0.008, 0.24), bevel=0.002, loc=(0, 0.124, -0.10), rot=(-0.12, 0, 0), mat=m_paper, parent=roll_piv, col=col)
    halo_beam = make_cylinder('PaperHaloBeam', 0.42, 0.14, 2.2, loc=(0, 0, 0.95), mat=m_halo, parent=paper_grp, col=col)
    halo_beam.visible_shadow = False
    # Comedic Golden Heavenly Spotlight shining down ONLY on the Holy Toilet Paper Roll!
    paper_spot = add_light('PaperHolyLight', 'SPOT', energy=0.0, color='#FDE68A', loc=(0, 0.1, 1.65), size=0.35, col=col)
    paper_spot.parent = paper_grp
    paper_spot.data.spot_size = math.radians(38)
    paper_spot.data.spot_blend = 0.45
    aim_object_at(paper_spot, (0, 0, 0))

    # ===== STUDIO 3-POINT BATHROOM LIGHTING (WARM CEILING + SOFT COOL FILL + CRISP RIM!) =====
    key_l = add_light('BathWarmKey', 'AREA', energy=145.0, color='#FFF3DC', loc=(-0.35, -0.65, 2.75), size=1.45, col=col)
    aim_object_at(key_l, (0, 0.55, 0.95))
    fill_l = add_light('BathCoolFill', 'AREA', energy=62.0, color='#BAE6FD', loc=(0.95, -1.45, 1.55), size=1.35, col=col)
    aim_object_at(fill_l, (0, 0.55, 0.90))
    rim_l = add_light('BathRimBack', 'AREA', energy=85.0, color='#E0F2FE', loc=(0.0, 1.15, 2.45), size=1.20, col=col)
    aim_object_at(rim_l, (0, 0.55, 1.05))
    corr_l = add_light('CorrLight', 'AREA', energy=130.0, color='#FEF3C7', loc=(0, -5.5, 2.75), size=2.4, col=col)
    aim_object_at(corr_l, (0, -5.5, 0.6))
    corr_far = add_light('CorrFarLight', 'AREA', energy=160.0, color='#FDE68A', loc=(0, -9.2, 2.60), size=2.0, col=col)
    aim_object_at(corr_far, (0, -8.5, 0.8))

    return {
        'root': root,
        'toilet': toilet,
        'paper_grp': paper_grp,
        'paper_spot': paper_spot,
        'key_l': key_l,
        'fill_l': fill_l,
    }
