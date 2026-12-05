"""Rich Stylized 3D Campus Commercial Walking Street + Animated Pedestrians for EP05!

Organized cleanly into Blender collections:
- Street_Ground: patterned pedestrian promenade, curbs, tactile strips, zebra crosswalk
- Street_Shops: 8 richly detailed 2-story pastel storefronts (4 Left + 4 Right) + 2 far horizon buildings,
  each with recessed glowing showcase windows, interior shelves/counters, doors, striped awnings,
  upper-floor windows, horizontal light-box signboards, and protruding vertical hanging signs!
- Street_Props_Atmosphere: grand pedestrian entrance archway, catenary overhead fairy string lights,
  blind-box vending machine, scratch-card lottery booth, café tables & striped patio umbrellas,
  streetlamps, layered trees in planters, benches, trash bins, bollards, parked campus scooters!
- Street_Pedestrians: 12 unique stylized vinyl pedestrians (diverse outfits, hair, backpacks, milk tea cups,
  shopping bags, smartphones) walking & chatting along BOTH sides of the commercial street!
"""
import math
from pathlib import Path
import bpy
import bmesh
from b_utils import (
    ensure_collection,
    link_obj,
    set_smooth,
    make_mat,
    make_empty,
    make_rbox,
    make_sphere,
    make_cylinder,
    make_capsule,
    make_torus_arc,
    key_transform,
)

TEX_STREET = Path(__file__).resolve().parent.parent / 'frames' / 'textures_shot01_v2' / 'street'


def _make_sign_quad(name, img_path, w, h, facing='-Y', loc=(0, 0, 0), emit=0.55, parent=None, col=None):
    """Build a crisp, non-mirrored textured quad facing '-Y', '+Y', '-X', or '+X' via bmesh."""
    hw, hh = w * 0.5, h * 0.5
    if facing == '-Y':
        verts = [(-hw, 0, -hh), (hw, 0, -hh), (hw, 0, hh), (-hw, 0, hh)]
    elif facing == '+Y':
        verts = [(hw, 0, -hh), (-hw, 0, -hh), (-hw, 0, hh), (hw, 0, hh)]
    elif facing == '-X':
        verts = [(0, hw, -hh), (0, -hw, -hh), (0, -hw, hh), (0, hw, hh)]
    elif facing == '+X':
        verts = [(0, -hw, -hh), (0, hw, -hh), (0, hw, hh), (0, -hw, hh)]
    else:
        raise ValueError(f'Unsupported facing: {facing}')

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new('UVMap')
    bverts = [bm.verts.new(v) for v in verts]
    face = bm.faces.new(bverts)
    for loop, uv in zip(face.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
        loop[uv_layer].uv = uv
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()

    mat_name = f'M_Sign_{Path(img_path).stem}_{int(emit * 100)}'
    if mat_name in bpy.data.materials:
        mat = bpy.data.materials[mat_name]
    else:
        mat = bpy.data.materials.new(mat_name)
        nt = mat.node_tree
        bsdf = nt.nodes.get('Principled BSDF')
        tex = nt.nodes.new('ShaderNodeTexImage')
        img = bpy.data.images.load(str(img_path), check_existing=True)
        try:
            img.pack()
        except Exception:
            pass
        tex.image = img
        nt.links.new(tex.outputs['Color'], bsdf.inputs['Base Color'])
        if emit > 0.0:
            nt.links.new(tex.outputs['Color'], bsdf.inputs['Emission Color'])
            bsdf.inputs['Emission Strength'].default_value = emit
        bsdf.inputs['Roughness'].default_value = 0.28
        mat.diffuse_color = (0.95, 0.95, 0.95, 1.0)

    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc
    obj.data.materials.append(mat)
    link_obj(obj, col)
    if parent is not None:
        obj.parent = parent
    return obj


def _build_ground(col):
    """Patterned commercial pedestrian promenade + raised sidewalks + curbs + crosswalk."""
    m_road = make_mat('ST_Paving', '#CBD5E1', roughness=0.72)
    m_pave_alt = make_mat('ST_PavingLight', '#E2E8F0', roughness=0.70)
    m_pave_mid = make_mat('ST_PavingMid', '#B8C4D4', roughness=0.75)
    m_walk = make_mat('ST_Sidewalk', '#F1F5F9', roughness=0.68)
    m_curb = make_mat('ST_Curb', '#94A3B8', roughness=0.65)
    m_tactile = make_mat('ST_Tactile', '#FACC15', roughness=0.55)
    m_stripe = make_mat('ST_Stripe', '#FFFFFF', roughness=0.55)

    # Main base slab spanning entire street
    make_rbox('Ground_Base', (26.0, 52.0, 0.30), bevel=0.02, loc=(0.0, 10.0, -0.15), mat=m_road, col=col)

    # Decorative alternating promenade paving bands down the center walkway
    for iy in range(-6, 28, 2):
        mat_tile = m_pave_alt if (iy // 2) % 2 == 0 else m_pave_mid
        make_rbox(f'Ground_Tile_{iy}', (6.2, 1.88, 0.025), bevel=0.008, loc=(0.0, iy + 0.5, 0.005), mat=mat_tile, col=col)

    # Center decorative diamond/runner strip along pedestrian street
    for iy in range(-4, 28, 3):
        make_rbox(f'Ground_CenterStone_{iy}', (0.72, 0.72, 0.028), bevel=0.010, loc=(0.0, iy + 0.5, 0.008), rot=(0, 0, math.pi / 4), mat=m_walk, col=col)

    # Zebra crosswalk stripes near street entrance (Y = -2.8)
    for ix in range(-3, 4):
        make_rbox(f'Crosswalk_{ix}', (0.48, 1.85, 0.026), bevel=0.006, loc=(ix * 0.85, -2.8, 0.010), mat=m_stripe, col=col)

    # Raised Left & Right Sidewalks + Beveled Curb Stones + Yellow Tactile Strips
    for side, sx in (('L', -1), ('R', 1)):
        make_rbox(f'Sidewalk_{side}', (8.5, 50.0, 0.14), bevel=0.025, loc=(sx * 7.45, 10.0, 0.05), mat=m_walk, col=col)
        make_rbox(f'Curb_{side}', (0.28, 50.0, 0.15), bevel=0.03, loc=(sx * 3.22, 10.0, 0.055), mat=m_curb, col=col)
        make_rbox(f'Tactile_{side}', (0.22, 46.0, 0.015), bevel=0.004, loc=(sx * 3.68, 10.0, 0.125), mat=m_tactile, col=col)


def _build_shop_building(
    name,
    side_sign,   # -1 for Left side (X < 0, faces +X), +1 for Right side (X > 0, faces -X)
    y_center,
    wall_hex,
    trim_hex,
    awn_hex,
    h_sign_file,
    v_sign_file,
    height=6.6,
    col=None,
):
    """Build a richly detailed 2-story stylized Pixar commercial storefront!"""
    # Building center sits at X = side_sign * 7.2, front facade sits cleanly at X = side_sign * 4.8!
    depth = 4.8
    width = 5.6
    cx = side_sign * (4.8 + depth * 0.5)
    face_x = -side_sign * (depth * 0.5)  # local X of street-facing wall
    inward = -side_sign                  # +1 for left buildings (faces +X), -1 for right buildings (faces -X)
    facing = '+X' if inward > 0 else '-X'

    root = make_empty(f'Shop_{name}', (cx, y_center, 0.12), col=col)

    m_wall = make_mat(f'{name}_wall', wall_hex, roughness=0.58)
    m_trim = make_mat(f'{name}_trim', trim_hex, roughness=0.48)
    m_plinth = make_mat('ST_Plinth', '#64748B', roughness=0.68)
    m_cream = make_mat('ST_CreamTrim', '#FFFDF7', roughness=0.45)
    m_awn1 = make_mat(f'{name}_awn1', awn_hex, roughness=0.46)
    m_awn2 = make_mat('ST_AwnWhite', '#FFFFFF', roughness=0.46)
    m_frame = make_mat('ST_WinFrame', '#1E293B', roughness=0.30, metallic=0.55)
    m_silver = make_mat('ST_Silver', '#CBD5E1', roughness=0.22, metallic=0.88)
    m_glass_warm = make_mat('ST_ShopGlassWarm', '#FEF3C7', roughness=0.08, coat=0.95, emission='#FDE68A', emission_strength=0.95)
    m_glass_up = make_mat('ST_UpperGlass', '#BAE6FD', roughness=0.06, coat=1.0, emission='#7DD3FC', emission_strength=0.28)
    m_shelf = make_mat('ST_InteriorShelf', '#B45309', roughness=0.55)
    m_ac = make_mat('ST_ACUnit', '#E2E8F0', roughness=0.42)

    # 1. Main 2-story building mass + stone base plinth + mid cornice + roof parapet
    make_rbox(f'{name}_body', (depth, width, height), bevel=0.14, loc=(0, 0, height * 0.5), mat=m_wall, parent=root, col=col)
    make_rbox(f'{name}_plinth', (depth + 0.14, width + 0.08, 0.42), bevel=0.05, loc=(0, 0, 0.21), mat=m_plinth, parent=root, col=col)
    make_rbox(f'{name}_cornice_mid', (depth + 0.22, width + 0.12, 0.20), bevel=0.05, loc=(0, 0, 3.25), mat=m_cream, parent=root, col=col)
    make_rbox(f'{name}_roof_cap', (depth + 0.28, width + 0.18, 0.34), bevel=0.08, loc=(0, 0, height + 0.12), mat=m_trim, parent=root, col=col)

    # Decorative vertical facade pilasters framing the storefront
    for dy in (-width * 0.46, width * 0.46):
        make_rbox(f'{name}_pil_{dy:.1f}', (0.24, 0.32, height - 0.2), bevel=0.05, loc=(face_x + inward * 0.05, dy, height * 0.5), mat=m_cream, parent=root, col=col)

    # 2. Ground-floor Shop Display Window + Warm Interior Counter/Goods + Glass Door
    # Display window on one side (y = -0.85), entrance door on the other side (y = +1.65)
    win_y = -0.75 * inward
    door_y = 1.65 * inward
    make_rbox(f'{name}_win_frame', (0.22, 2.95, 2.05), bevel=0.04, loc=(face_x + inward * 0.04, win_y, 1.48), mat=m_frame, parent=root, col=col)
    make_rbox(f'{name}_win_glass', (0.14, 2.70, 1.80), bevel=0.02, loc=(face_x + inward * 0.08, win_y, 1.48), mat=m_glass_warm, parent=root, col=col)
    # Crisp window sill & display mullions + cute colorful showcase items visible right in window!
    make_rbox(f'{name}_win_sill', (0.34, 3.12, 0.14), bevel=0.03, loc=(face_x + inward * 0.12, win_y, 0.44), mat=m_cream, parent=root, col=col)
    make_rbox(f'{name}_win_mull', (0.18, 0.08, 1.85), bevel=0.02, loc=(face_x + inward * 0.11, win_y, 1.48), mat=m_frame, parent=root, col=col)
    make_rbox(f'{name}_win_counter', (0.20, 2.55, 0.12), bevel=0.02, loc=(face_x + inward * 0.13, win_y, 0.72), mat=m_shelf, parent=root, col=col)

    # Glass entrance door + metallic pull handle
    make_rbox(f'{name}_door_fr', (0.20, 1.25, 2.30), bevel=0.04, loc=(face_x + inward * 0.04, door_y, 1.22), mat=m_frame, parent=root, col=col)
    make_rbox(f'{name}_door_gl', (0.14, 1.02, 2.05), bevel=0.02, loc=(face_x + inward * 0.08, door_y, 1.22), mat=m_glass_warm, parent=root, col=col)
    make_cylinder(f'{name}_door_hdl', 0.022, 0.022, 0.55, loc=(face_x + inward * 0.19, door_y - 0.30 * inward, 1.15), mat=m_silver, parent=root, col=col)

    # 3. 3D Striped Scalloped Awning protruding cleanly over storefront!
    n_stripes = 7
    awn_span = 4.65
    sw = awn_span / n_stripes
    for si in range(n_stripes):
        sy = -awn_span * 0.5 + (si + 0.5) * sw
        mat_s = m_awn1 if si % 2 == 0 else m_awn2
        # Sloped canopy rib
        make_rbox(
            f'{name}_awn_{si}', (0.98, sw + 0.01, 0.14), bevel=0.04,
            loc=(face_x + inward * 0.48, sy, 2.68),
            rot=(0.0, -inward * 0.36, 0.0),
            mat=mat_s, parent=root, col=col,
        )
        # Cute rounded front scallop flap
        make_sphere(
            f'{name}_awns_{si}', sw * 0.44, scale=(0.35, 1.0, 0.85),
            loc=(face_x + inward * 0.92, sy, 2.48),
            mat=mat_s, parent=root, col=col,
        )

    # 4. Framed Horizontal Light-Box Shop Signboard above awning!
    make_rbox(f'{name}_sign_box', (0.26, 4.35, 1.08), bevel=0.05, loc=(face_x + inward * 0.14, 0.0, 3.68), mat=m_frame, parent=root, col=col)
    h_path = TEX_STREET / h_sign_file
    if h_path.exists():
        _make_sign_quad(
            f'{name}_sign_face', h_path, 4.15, 0.92,
            facing=facing, loc=(face_x + inward * 0.285, 0.0, 3.68),
            emit=0.58, parent=root, col=col,
        )

    # 5. Protruding Vertical Hanging Side-Signboard (Iconic Asian Commercial Street Silhouette!)
    v_y = -2.05 * inward
    # Two horizontal metal mounting brackets jutting out into the street
    for bz in (3.15, 4.45):
        make_cylinder(f'{name}_vbr_{bz:.1f}', 0.032, 0.032, 0.95, loc=(face_x + inward * 0.46, v_y, bz), rot=(0, math.pi / 2, 0), mat=m_frame, parent=root, col=col)
    # Light-box cabinet protruding at X_local = face_x + inward * 0.95 (world X = +/- 3.85!)
    make_rbox(f'{name}_vbox', (0.68, 0.18, 1.95), bevel=0.04, loc=(face_x + inward * 0.96, v_y, 3.80), mat=m_frame, parent=root, col=col)
    v_path = TEX_STREET / v_sign_file
    if v_path.exists():
        # Double-sided vertical sign facing BOTH -Y (toward Shot 01 camera!) AND +Y!
        _make_sign_quad(f'{name}_vface_F', v_path, 0.60, 1.82, facing='-Y', loc=(face_x + inward * 0.96, v_y - 0.10, 3.80), emit=0.72, parent=root, col=col)
        _make_sign_quad(f'{name}_vface_B', v_path, 0.60, 1.82, facing='+Y', loc=(face_x + inward * 0.96, v_y + 0.10, 3.80), emit=0.72, parent=root, col=col)

    # 6. Second-Floor Windows + Planter Ledges + Rooftop AC Details
    for wi, wy in enumerate((-1.45, 0.0, 1.45)):
        make_rbox(f'{name}_uwin_fr_{wi}', (0.18, 1.05, 1.32), bevel=0.04, loc=(face_x + inward * 0.03, wy, 5.15), mat=m_cream, parent=root, col=col)
        make_rbox(f'{name}_uwin_gl_{wi}', (0.14, 0.84, 1.10), bevel=0.02, loc=(face_x + inward * 0.07, wy, 5.15), mat=m_glass_up, parent=root, col=col)
        make_rbox(f'{name}_uwin_sill_{wi}', (0.26, 1.18, 0.11), bevel=0.03, loc=(face_x + inward * 0.09, wy, 4.46), mat=m_trim, parent=root, col=col)

    # Rooftop AC box detail for authentic lived-in skyline
    make_rbox(f'{name}_ac', (0.75, 0.95, 0.68), bevel=0.06, loc=(-inward * 0.6, 1.2, height + 0.50), mat=m_ac, parent=root, col=col)
    return root


def _build_street_props_and_atmosphere(col):
    """Archway, overhead fairy string lights, blind-box machine, lottery booth, café umbrellas,
    streetlamps, layered trees, benches, trash bins, bollards & parked campus scooters!"""
    m_pole = make_mat('ST_Iron', '#1E293B', roughness=0.30, metallic=0.75)
    m_gold = make_mat('ST_GoldTrim', '#FACC15', roughness=0.28, metallic=0.55)
    m_cyan_em = make_mat('ST_ArchCyan', '#38BDF8', roughness=0.15, emission='#38BDF8', emission_strength=4.2)
    m_lamp_em = make_mat('ST_LampGlow', '#FEF3C7', roughness=0.10, emission='#FDE68A', emission_strength=5.8)
    m_bulb_warm = make_mat('ST_StringBulb', '#FEF08A', roughness=0.10, emission='#FDE047', emission_strength=6.5)
    m_bulb_pink = make_mat('ST_StringPink', '#FBCFE8', roughness=0.10, emission='#F472B6', emission_strength=5.0)
    m_bulb_cyan = make_mat('ST_StringCyan', '#BAE6FD', roughness=0.10, emission='#38BDF8', emission_strength=5.0)
    m_wood = make_mat('ST_Wood', '#B45309', roughness=0.62)
    m_trunk = make_mat('ST_Trunk', '#7C3F1A', roughness=0.78)
    m_leaf1 = make_mat('ST_Leaf1', '#22C55E', roughness=0.55)
    m_leaf2 = make_mat('ST_Leaf2', '#4ADE80', roughness=0.52)
    m_leaf3 = make_mat('ST_Leaf3', '#16A34A', roughness=0.60)
    m_planter = make_mat('ST_Planter', '#94A3B8', roughness=0.65)
    m_soil = make_mat('ST_Soil', '#451A03', roughness=0.88)
    m_flw1 = make_mat('ST_FlwPink', '#F472B6', roughness=0.45)
    m_flw2 = make_mat('ST_FlwYel', '#FACC15', roughness=0.45)
    m_white = make_mat('ST_PropWhite', '#FFFFFF', roughness=0.38)
    m_pink = make_mat('ST_PropPink', '#EC4899', roughness=0.35, coat=0.25)
    m_red = make_mat('ST_PropRed', '#EF4444', roughness=0.38)
    m_teal = make_mat('ST_PropTeal', '#14B8A6', roughness=0.40)
    m_sky = make_mat('ST_PropSky', '#38BDF8', roughness=0.35)
    m_glass = make_mat('ST_PropGlass', '#E0F2FE', roughness=0.06, coat=1.0, alpha=0.34)

    # ===== 1. GRAND PEDESTRIAN STREET ARCHWAY (`大学商业街 · 步行区`) at Y = +13.5m =====
    arch = make_empty('Street_Archway', (0.0, 13.5, 0.0), col=col)
    for sx in (-1, 1):
        make_cylinder(f'Arch_Pillar_{sx}', 0.24, 0.28, 5.4, segments=20, loc=(sx * 3.55, 0, 2.7), mat=m_pole, parent=arch, col=col)
        make_rbox(f'Arch_Base_{sx}', (0.72, 0.72, 0.55), bevel=0.08, loc=(sx * 3.55, 0, 0.275), mat=m_planter, parent=arch, col=col)
        make_torus_arc(f'Arch_Ring_{sx}', 0.29, 0.038, 0, math.pi * 2, major_seg=20, loc=(sx * 3.55, 0, 4.4), mat=m_cyan_em, parent=arch, col=col)
    make_rbox('Arch_Beam', (7.8, 0.50, 1.32), bevel=0.10, loc=(0, 0, 5.25), mat=m_pole, parent=arch, col=col)
    make_rbox('Arch_TopLED', (7.5, 0.54, 0.10), bevel=0.03, loc=(0, 0, 5.92), mat=m_cyan_em, parent=arch, col=col)
    arch_tex = TEX_STREET / 'arch_main.png'
    if arch_tex.exists():
        _make_sign_quad('Arch_Sign_F', arch_tex, 7.1, 1.12, facing='-Y', loc=(0, -0.27, 5.25), emit=0.68, parent=arch, col=col)
        _make_sign_quad('Arch_Sign_B', arch_tex, 7.1, 1.12, facing='+Y', loc=(0, 0.27, 5.25), emit=0.68, parent=arch, col=col)

    # ===== 2. OVERHEAD CATENARY FAIRY STRING LIGHTS (warm glowing bokeh across BOTH +Y & -Y sky!) =====
    bulb_mats = (m_bulb_warm, m_bulb_pink, m_bulb_warm, m_bulb_cyan)
    for si, sy in enumerate((-6.2, -2.4, 2.6, 6.8, 10.6, 16.4, 20.8)):
        n_b = 11
        z_anchor = 5.65 if sy in (10.6, 16.4) else 5.35
        for bi in range(n_b):
            u = bi / (n_b - 1)
            bx = -4.3 + 8.6 * u
            sag = 0.56 * (1.0 - (2.0 * u - 1.0) ** 2)
            bz = z_anchor - sag
            b = make_sphere(f'StringBulb_{si}_{bi}', 0.095, loc=(bx, sy, bz), mat=bulb_mats[(si + bi) % len(bulb_mats)], col=col)
            b.visible_shadow = False
        # Thin dark cable segments connecting the string across
        for ci in range(n_b - 1):
            u0, u1 = ci / (n_b - 1), (ci + 1) / (n_b - 1)
            x0, x1 = -4.3 + 8.6 * u0, -4.3 + 8.6 * u1
            z0 = z_anchor - 0.56 * (1.0 - (2.0 * u0 - 1.0) ** 2)
            z1 = z_anchor - 0.56 * (1.0 - (2.0 * u1 - 1.0) ** 2)
            dx, dz = x1 - x0, z1 - z0
            seg_len = math.hypot(dx, dz)
            ang = math.atan2(dz, dx)
            make_cylinder(
                f'StringWire_{si}_{ci}', 0.012, 0.012, seg_len, segments=6,
                loc=((x0 + x1) * 0.5, sy, (z0 + z1) * 0.5),
                rot=(0.0, math.pi / 2 - ang, 0.0),
                mat=m_pole, col=col,
            )

    # ===== 2B. RADIANT SUNLIT SKY CLOUDS & WARM SUN DISC (visible when looking UP in Eye-POV!) =====
    m_cloud = make_mat('ST_SkyCloud', '#FFFFFF', roughness=0.90, emission='#FFFFFF', emission_strength=0.55)
    m_sun = make_mat('ST_SkySun', '#FFFBEB', roughness=0.05, emission='#FEF08A', emission_strength=9.5)
    sun_orb = make_sphere('Sky_SunDisc', 1.45, loc=(-4.2, -24.0, 19.5), mat=m_sun, col=col)
    sun_orb.visible_shadow = False
    for ci, (cx, cy, cz, cs) in enumerate((
        (3.8, -18.5, 14.5, 1.35),
        (-5.5, -21.0, 15.8, 1.50),
        (0.5, -23.5, 18.2, 1.25),
        (6.2, 22.0, 14.0, 1.40),
        (-4.8, 24.0, 15.2, 1.30),
    )):
        c1 = make_sphere(f'Sky_CldA_{ci}', 1.25 * cs, scale=(1.7, 0.75, 0.60), loc=(cx, cy, cz), mat=m_cloud, col=col)
        c2 = make_sphere(f'Sky_CldB_{ci}', 0.92 * cs, scale=(1.4, 0.75, 0.65), loc=(cx - 1.05 * cs, cy, cz - 0.18), mat=m_cloud, col=col)
        c3 = make_sphere(f'Sky_CldC_{ci}', 0.85 * cs, scale=(1.35, 0.75, 0.62), loc=(cx + 0.98 * cs, cy, cz - 0.20), mat=m_cloud, col=col)
        c1.visible_shadow = c2.visible_shadow = c3.visible_shadow = False

    # ===== 3. HERO STORY PROPS ON SIDEWALKS (Blind-Box Vending Machine + Scratch-Card Booth!) =====
    # Blind-Box Machine on Right Sidewalk (X = +4.1, Y = +5.2) facing into street (-X)
    bb = make_empty('Prop_BlindBoxMachine', (4.12, 5.2, 0.12), rot=(0, 0, -math.pi / 2), col=col)
    make_rbox('BB_Body', (1.35, 0.85, 2.25), bevel=0.08, loc=(0, 0, 1.125), mat=m_pink, parent=bb, col=col)
    make_rbox('BB_InnerBack', (1.08, 0.12, 1.12), bevel=0.02, loc=(0, 0.05, 1.28), mat=m_white, parent=bb, col=col)
    # 3 shelves of colorful mini blind-box cubes inside!
    box_mats = (m_sky, m_gold, m_teal, m_red, m_pink)
    for row in range(3):
        rz = 0.88 + row * 0.34
        make_rbox(f'BB_Shelf_{row}', (1.06, 0.36, 0.04), bevel=0.01, loc=(0, -0.15, rz - 0.10), mat=m_white, parent=bb, col=col)
        for col_i in range(4):
            make_rbox(
                f'BB_Cube_{row}_{col_i}', (0.18, 0.18, 0.20), bevel=0.03,
                loc=(-0.36 + col_i * 0.24, -0.18, rz + 0.02),
                mat=box_mats[(row * 4 + col_i) % len(box_mats)], parent=bb, col=col,
            )
    bb_gl = make_rbox('BB_Glass', (1.10, 0.04, 1.16), bevel=0.01, loc=(0, -0.43, 1.28), mat=m_glass, parent=bb, col=col)
    bb_gl.visible_shadow = False
    make_rbox('BB_Slot', (0.78, 0.15, 0.30), bevel=0.04, loc=(0, -0.38, 0.36), mat=m_pole, parent=bb, col=col)
    bb_tex = TEX_STREET / 'prop_blindbox.png'
    if bb_tex.exists():
        _make_sign_quad('BB_Header', bb_tex, 1.22, 0.44, facing='-Y', loc=(0, -0.44, 2.02), emit=0.75, parent=bb, col=col)

    # Scratch-Card Lottery Stall on Right Sidewalk (X = +4.05, Y = +8.2) facing -X
    lot = make_empty('Prop_LotteryStall', (4.05, 8.2, 0.12), rot=(0, 0, -math.pi / 2), col=col)
    make_rbox('Lot_Counter', (1.65, 0.88, 0.96), bevel=0.06, loc=(0, 0, 0.48), mat=m_red, parent=lot, col=col)
    make_rbox('Lot_Top', (1.76, 0.96, 0.10), bevel=0.03, loc=(0, 0, 0.98), mat=m_gold, parent=lot, col=col)
    for px in (-0.74, 0.74):
        make_cylinder(f'Lot_Post_{px}', 0.035, 0.035, 1.35, loc=(px, -0.36, 1.62), mat=m_pole, parent=lot, col=col)
        make_cylinder(f'Lot_PostB_{px}', 0.035, 0.035, 1.35, loc=(px, 0.36, 1.62), mat=m_pole, parent=lot, col=col)
    make_rbox('Lot_Roof', (1.88, 1.08, 0.24), bevel=0.06, loc=(0, 0, 2.34), mat=m_red, parent=lot, col=col)
    lot_tex = TEX_STREET / 'prop_scratch.png'
    if lot_tex.exists():
        _make_sign_quad('Lot_Sign', lot_tex, 1.56, 0.56, facing='-Y', loc=(0, -0.45, 0.52), emit=0.55, parent=lot, col=col)

    # ===== 4. OUTDOOR MILK-TEA / CAFÉ PATIO TABLES + STRIPED UMBRELLAS =====
    for ci, (cx, cy, u_mat) in enumerate(((-3.95, 2.4, m_pink), (3.95, 2.3, m_teal), (-3.95, 8.4, m_gold))):
        cafe = make_empty(f'CafeSet_{ci}', (cx, cy, 0.12), col=col)
        make_cylinder(f'Cafe_Pole_{ci}', 0.04, 0.04, 0.72, loc=(0, 0, 0.36), mat=m_pole, parent=cafe, col=col)
        make_cylinder(f'Cafe_Base_{ci}', 0.26, 0.28, 0.05, loc=(0, 0, 0.025), mat=m_pole, parent=cafe, col=col)
        make_cylinder(f'Cafe_Top_{ci}', 0.48, 0.48, 0.06, bevel=0.015, loc=(0, 0, 0.74), mat=m_white, parent=cafe, col=col)
        # Cute boba cup on table
        make_cylinder(f'Cafe_Cup_{ci}', 0.055, 0.042, 0.15, loc=(0.12, -0.10, 0.85), mat=m_pink, parent=cafe, col=col)
        # Patio umbrella
        make_cylinder(f'Cafe_UPole_{ci}', 0.028, 0.028, 2.25, loc=(0, 0, 1.18), mat=m_pole, parent=cafe, col=col)
        make_cylinder(f'Cafe_UCanopy_{ci}', 1.05, 0.08, 0.42, segments=12, loc=(0, 0, 2.32), mat=u_mat, parent=cafe, col=col)
        # 2 cute cafe stools
        for sy in (-0.68, 0.68):
            make_cylinder(f'Cafe_ChL_{ci}_{sy:.1f}', 0.035, 0.035, 0.45, loc=(0, sy, 0.225), mat=m_pole, parent=cafe, col=col)
            make_cylinder(f'Cafe_ChS_{ci}_{sy:.1f}', 0.19, 0.19, 0.06, bevel=0.015, loc=(0, sy, 0.46), mat=m_wood, parent=cafe, col=col)

    # ===== 5. STYLIZED DOUBLE-GLOBE STREETLAMPS ALONG BOTH CURBS (spaced cleanly between vertical signs!) =====
    for side, sx in (('L', -1), ('R', 1)):
        for li, ly in enumerate((1.6, 7.9, 14.2, 20.2)):
            lp = make_empty(f'Lamp_{side}_{li}', (sx * 3.28, ly, 0.12), col=col)
            make_cylinder(f'LP_Base_{side}_{li}', 0.12, 0.08, 0.42, loc=(0, 0, 0.21), mat=m_pole, parent=lp, col=col)
            make_cylinder(f'LP_Post_{side}_{li}', 0.052, 0.042, 3.45, loc=(0, 0, 2.05), mat=m_pole, parent=lp, col=col)
            make_rbox(f'LP_Cross_{side}_{li}', (0.72, 0.07, 0.07), bevel=0.02, loc=(0, 0, 3.68), mat=m_pole, parent=lp, col=col)
            for gx in (-0.32, 0.32):
                g = make_sphere(f'LP_Globe_{side}_{li}_{gx:.1f}', 0.15, loc=(gx, 0, 3.86), mat=m_lamp_em, parent=lp, col=col)
                g.visible_shadow = False

    # ===== 6. LUSH LAYERED STREET TREES IN STONE PLANTERS + FLOWER BOXES =====
    for side, sx in (('L', -1), ('R', 1)):
        for ti, ty in enumerate((3.6, 9.8, 16.0, 22.0)):
            tr = make_empty(f'Tree_{side}_{ti}', (sx * 3.55, ty, 0.12), col=col)
            make_rbox(f'Tr_Pit_{side}_{ti}', (1.05, 1.05, 0.24), bevel=0.05, loc=(0, 0, 0.12), mat=m_planter, parent=tr, col=col)
            make_rbox(f'Tr_Soil_{side}_{ti}', (0.86, 0.86, 0.22), bevel=0.02, loc=(0, 0, 0.14), mat=m_soil, parent=tr, col=col)
            make_cylinder(f'Tr_Trk_{side}_{ti}', 0.15, 0.10, 2.15, loc=(0, 0, 1.15), mat=m_trunk, parent=tr, col=col)
            # Multi-puff stylized Pixar canopy
            make_sphere(f'Tr_LfA_{side}_{ti}', 0.92, loc=(0, 0, 2.65), mat=m_leaf1, parent=tr, col=col)
            make_sphere(f'Tr_LfB_{side}_{ti}', 0.72, loc=(-sx * 0.42, -0.35, 2.38), mat=m_leaf2, parent=tr, col=col)
            make_sphere(f'Tr_LfC_{side}_{ti}', 0.68, loc=(sx * 0.38, 0.36, 2.42), mat=m_leaf3, parent=tr, col=col)
            make_sphere(f'Tr_LfD_{side}_{ti}', 0.56, loc=(0.10, -0.25, 3.18), mat=m_leaf2, parent=tr, col=col)

    # ===== 7. WOODEN BENCHES, TRASH BINS, FLOWER PLANTERS & BOLLARDS =====
    for bi, (bx, by, rot_z) in enumerate(((-3.45, 5.2, 0.0), (3.45, 11.4, math.pi), (-3.45, 14.6, 0.0))):
        bn = make_empty(f'Bench_{bi}', (bx, by, 0.12), rot=(0, 0, rot_z), col=col)
        make_rbox(f'Bn_Seat_{bi}', (0.48, 1.48, 0.08), bevel=0.02, loc=(0, 0, 0.46), mat=m_wood, parent=bn, col=col)
        make_rbox(f'Bn_Back_{bi}', (0.08, 1.48, 0.38), bevel=0.02, loc=(-0.22, 0, 0.74), rot=(0, -0.18, 0), mat=m_wood, parent=bn, col=col)
        for ly in (-0.56, 0.56):
            make_rbox(f'Bn_Leg_{bi}_{ly:.1f}', (0.44, 0.08, 0.46), bevel=0.02, loc=(0, ly, 0.23), mat=m_pole, parent=bn, col=col)

    # Cute street trash bins & flower boxes
    for di, (dx, dy) in enumerate(((3.42, 3.6), (-3.42, 6.8), (3.42, 14.8))):
        make_rbox(f'TrashBin_{di}', (0.42, 0.56, 0.82), bevel=0.07, loc=(dx, dy, 0.53), mat=m_teal if di % 2 == 0 else m_sky, col=col)
        make_rbox(f'TrashTop_{di}', (0.46, 0.60, 0.12), bevel=0.04, loc=(dx, dy, 0.96), mat=m_pole, col=col)

    # Low stone bollards framing street mouth
    for side, sx in (('L', -1), ('R', 1)):
        for iy in (-1.2, 1.6, 4.6, 7.6, 10.6):
            make_cylinder(f'Bollard_{side}_{iy}', 0.09, 0.09, 0.64, bevel=0.03, loc=(sx * 3.16, iy, 0.34), mat=m_planter, col=col)
            make_torus_arc(f'BollRing_{side}_{iy}', 0.092, 0.012, 0, math.pi * 2, major_seg=14, loc=(sx * 3.16, iy, 0.56), mat=m_gold, col=col)

    # Colorful sidewalk flower planter boxes
    for fi, (fx, fy) in enumerate(((-3.45, 0.8), (3.45, 0.8), (-3.45, 11.2))):
        make_rbox(f'FlwBox_{fi}', (0.48, 1.15, 0.36), bevel=0.05, loc=(fx, fy, 0.30), mat=m_white, col=col)
        for k in range(5):
            ky = fy - 0.38 + k * 0.19
            make_sphere(f'FlwBush_{fi}_{k}', 0.14, loc=(fx, ky, 0.52), mat=m_leaf2, col=col)
            make_sphere(f'FlwBlm_{fi}_{k}', 0.07, loc=(fx + (0.04 if k % 2 else -0.04), ky, 0.64), mat=m_flw1 if k % 2 == 0 else m_flw2, col=col)

    # 2 Cute Parked Campus E-Scooters along the curb
    for si, (sx_pos, sy_pos, s_rot, sc_mat) in enumerate(((-3.55, -0.6, 0.35, m_sky), (3.55, 13.0, -2.85, m_gold))):
        sc = make_empty(f'Scooter_{si}', (sx_pos, sy_pos, 0.12), rot=(0, 0, s_rot), col=col)
        make_rbox(f'Sc_Deck_{si}', (0.28, 0.92, 0.08), bevel=0.03, loc=(0, 0, 0.24), mat=sc_mat, parent=sc, col=col)
        for wy in (-0.36, 0.36):
            make_cylinder(f'Sc_Whl_{si}_{wy:.1f}', 0.18, 0.18, 0.09, loc=(0, wy, 0.18), rot=(0, math.pi / 2, 0), mat=m_pole, parent=sc, col=col)
        make_cylinder(f'Sc_Stem_{si}', 0.035, 0.035, 0.82, loc=(0, -0.34, 0.62), rot=(0.18, 0, 0), mat=m_pole, parent=sc, col=col)
        make_cylinder(f'Sc_Bar_{si}', 0.025, 0.025, 0.46, loc=(0, -0.40, 1.00), rot=(0, math.pi / 2, 0), mat=m_pole, parent=sc, col=col)
        make_rbox(f'Sc_Seat_{si}', (0.24, 0.34, 0.12), bevel=0.05, loc=(0, 0.16, 0.64), mat=m_pole, parent=sc, col=col)

    # Distant end-of-street skyline buildings (Y = +26..+29m) with stylized windows & roof trim!
    m_far_win = make_mat('ST_FarWin', '#E0F2FE', roughness=0.10, coat=0.9, emission='#BAE6FD', emission_strength=0.45)
    far_specs = [
        ('Far_Bld_L', -4.5, 27.5, 7.5, 5.0, 9.5, '#BAE6FD', '#38BDF8'),
        ('Far_Bld_C', 1.5, 29.0, 8.0, 5.5, 11.2, '#FDE68A', '#F59E0B'),
        ('Far_Bld_R', 8.2, 26.8, 7.2, 5.0, 8.8, '#FBCFE8', '#F472B6'),
    ]
    for fnm, fx, fy, fw, fd, fh, fcol, ftrim in far_specs:
        fb = make_empty(fnm, (fx, fy, 0.0), col=col)
        make_rbox(f'{fnm}_body', (fw, fd, fh), bevel=0.22, loc=(0, 0, fh * 0.5), mat=make_mat(f'M_{fnm}', fcol, roughness=0.58), parent=fb, col=col)
        make_rbox(f'{fnm}_roof', (fw + 0.3, fd + 0.3, 0.38), bevel=0.08, loc=(0, 0, fh + 0.15), mat=make_mat(f'M_{fnm}_tr', ftrim, roughness=0.48), parent=fb, col=col)
        for rz in range(2, int(fh) - 1, 2):
            for rx in (-fw * 0.28, 0.0, fw * 0.28):
                make_rbox(f'{fnm}_w_{rz}_{rx:.1f}', (1.15, 0.14, 1.10), bevel=0.03, loc=(rx, -fd * 0.5 - 0.02, rz + 0.6), mat=m_far_win, parent=fb, col=col)


def create_street_pedestrian(
    name,
    top_hex='#F97316',
    pants_hex='#334155',
    hair_hex='#1E1B18',
    shoe_hex='#FFFFFF',
    hair_style='classic',    # 'classic' | 'ponytail' | 'cap' | 'bob'
    prop=None,               # None | 'boba' | 'bag' | 'phone' | 'backpack'
    col=None,
):
    """Build a charming, lively stylized vinyl pedestrian matching Xiaojiu's exact Pop-Mart/Pixar style!"""
    p = name + '_'
    m_skin = make_mat(f'{p}skin', '#F3BC96', roughness=0.46, sss=0.18, coat=0.06)
    m_top = make_mat(f'{p}top', top_hex, roughness=0.52, coat=0.06)
    m_pants = make_mat(f'{p}pants', pants_hex, roughness=0.58)
    m_white = make_mat(f'{p}white', '#F8FAFC', roughness=0.42)
    m_shoe = make_mat(f'{p}shoe', shoe_hex, roughness=0.36, coat=0.18)
    m_hair = make_mat(f'{p}hair', hair_hex, roughness=0.38, coat=0.20)
    m_eye = make_mat(f'{p}eye', '#111827', roughness=0.12, coat=0.75)
    m_eye_w = make_mat(f'{p}eyew', '#FFFFFF', roughness=0.12)
    m_blush = make_mat(f'{p}blush', '#FB7185', roughness=0.55, alpha=0.42)

    root = make_empty(f'{p}root', (0, 0, 0), col=col)
    pelvis = make_empty(f'{p}pelvis', (0, 0, 0.64), parent=root, col=col)
    torso = make_empty(f'{p}torso', (0, 0, 0.08), parent=pelvis, col=col)
    head = make_empty(f'{p}head', (0, 0, 0.56), parent=torso, col=col)

    make_rbox(f'{p}pelvis_m', (0.42, 0.28, 0.16), bevel=0.06, loc=(0, 0, -0.02), mat=m_pants, parent=pelvis, col=col)
    make_rbox(f'{p}hem', (0.45, 0.30, 0.09), bevel=0.032, loc=(0, 0, 0.03), mat=m_white, parent=torso, col=col)
    make_rbox(f'{p}body', (0.47, 0.33, 0.44), bevel=0.095, loc=(0, 0, 0.24), taper_top=0.90, mat=m_top, parent=torso, col=col)
    make_cylinder(f'{p}neck', 0.078, 0.074, 0.12, loc=(0, 0, 0.50), mat=m_skin, parent=torso, col=col)

    # Optional cute backpack
    if prop == 'backpack':
        m_bp = make_mat(f'{p}bp', '#1E293B', roughness=0.52)
        make_rbox(f'{p}backpack', (0.34, 0.16, 0.36), bevel=0.07, loc=(0, 0.22, 0.25), mat=m_bp, parent=torso, col=col)

    arms = {}
    for side, sx in (('L', 1), ('R', -1)):
        sh = make_empty(f'{p}sh_{side}', (sx * 0.285, 0, 0.41), parent=torso, col=col)
        make_sphere(f'{p}shc_{side}', 0.084, mat=m_top, parent=sh, col=col)
        make_rbox(f'{p}ua_{side}', (0.155, 0.155, 0.24), bevel=0.058, loc=(0, 0, -0.12), mat=m_top, parent=sh, col=col)
        el = make_empty(f'{p}el_{side}', (0, 0, -0.23), parent=sh, col=col)
        make_rbox(f'{p}fa_{side}', (0.140, 0.140, 0.21), bevel=0.052, loc=(0, 0, -0.105), mat=m_top, parent=el, col=col)
        make_rbox(f'{p}hd_{side}', (0.105, 0.098, 0.115), bevel=0.044, loc=(0, 0, -0.24), mat=m_skin, parent=el, col=col)
        arms[side] = {'shoulder': sh, 'elbow': el}

    legs = {}
    for side, sx in (('L', 1), ('R', -1)):
        hp = make_empty(f'{p}hp_{side}', (sx * 0.130, 0, -0.04), parent=pelvis, col=col)
        make_rbox(f'{p}th_{side}', (0.180, 0.185, 0.265), bevel=0.062, loc=(0, 0, -0.13), mat=m_pants, parent=hp, col=col)
        kn = make_empty(f'{p}kn_{side}', (0, 0, -0.26), parent=hp, col=col)
        make_rbox(f'{p}shn_{side}', (0.165, 0.170, 0.25), bevel=0.058, loc=(0, 0, -0.125), mat=m_pants, parent=kn, col=col)
        make_rbox(f'{p}sl_{side}', (0.175, 0.270, 0.052), bevel=0.02, loc=(0, -0.04, -0.305), mat=m_white, parent=kn, col=col)
        make_rbox(f'{p}shu_{side}', (0.164, 0.240, 0.078), bevel=0.034, loc=(0, -0.03, -0.26), mat=m_shoe, parent=kn, col=col)
        legs[side] = {'hip': hp, 'knee': kn}

    # Head + cute stylized face + varied hair
    hz = 0.23
    make_rbox(f'{p}head_m', (0.52, 0.48, 0.45), bevel=0.155, segments=4, loc=(0, 0, hz), mat=m_skin, parent=head, col=col)
    make_sphere(f'{p}nose', 0.028, loc=(0, -0.246, hz - 0.03), mat=m_skin, parent=head, col=col)
    for sx in (-1, 1):
        make_sphere(f'{p}ear_{sx}', 0.058, scale=(0.55, 0.72, 0.92), loc=(sx * 0.262, 0.015, hz - 0.02), mat=m_skin, parent=head, col=col)
        make_sphere(f'{p}eye_{sx}', 0.036, scale=(0.95, 0.40, 1.12), loc=(sx * 0.110, -0.242, hz - 0.012), mat=m_eye, parent=head, col=col)
        make_sphere(f'{p}glint_{sx}', 0.011, loc=(sx * 0.110 - 0.010, -0.254, hz + 0.002), mat=m_eye_w, parent=head, col=col)
        make_sphere(f'{p}bl_{sx}', 0.028, scale=(1.2, 0.15, 0.55), loc=(sx * 0.155, -0.238, hz - 0.072), mat=m_blush, parent=head, col=col)
    # Cute cheerful tiny smile arc
    make_torus_arc(f'{p}smile', 0.042, 0.008, math.pi * 1.15, math.pi * 1.85, major_seg=14, loc=(0, -0.244, hz - 0.095), rot=(math.pi / 2, 0, 0), mat=m_eye, parent=head, col=col)

    # Hair variations
    make_rbox(f'{p}hair_c', (0.55, 0.51, 0.23), bevel=0.11, loc=(0, 0.02, hz + 0.155), mat=m_hair, parent=head, col=col)
    make_rbox(f'{p}hair_b', (0.54, 0.22, 0.32), bevel=0.09, loc=(0, 0.165, hz + 0.01), mat=m_hair, parent=head, col=col)
    if hair_style == 'ponytail':
        make_sphere(f'{p}pony', 0.145, scale=(0.85, 1.15, 1.35), loc=(0, 0.31, hz + 0.04), mat=m_hair, parent=head, col=col)
    elif hair_style == 'bob':
        for sx in (-1, 1):
            make_rbox(f'{p}bob_{sx}', (0.11, 0.24, 0.34), bevel=0.05, loc=(sx * 0.245, 0.03, hz - 0.03), mat=m_hair, parent=head, col=col)
    elif hair_style == 'cap':
        m_cap = make_mat(f'{p}cap', '#0EA5E9' if top_hex != '#0EA5E9' else '#FACC15', roughness=0.50)
        make_rbox(f'{p}cap_dome', (0.56, 0.52, 0.18), bevel=0.09, loc=(0, 0.01, hz + 0.19), mat=m_cap, parent=head, col=col)
        make_rbox(f'{p}cap_brim', (0.44, 0.24, 0.04), bevel=0.018, loc=(0, -0.26, hz + 0.125), rot=(0.12, 0, 0), mat=m_cap, parent=head, col=col)

    # Handheld props!
    if prop == 'boba':
        m_cup = make_mat(f'{p}boba_cup', '#FDE68A', roughness=0.22, coat=0.5)
        m_straw = make_mat(f'{p}straw', '#EC4899', roughness=0.35)
        make_cylinder(f'{p}cup', 0.062, 0.048, 0.18, loc=(0, -0.05, -0.22), rot=(0.25, 0, 0), mat=m_cup, parent=arms['R']['elbow'], col=col)
        make_cylinder(f'{p}straw', 0.010, 0.010, 0.24, loc=(0, -0.05, -0.14), rot=(0.25, 0, 0), mat=m_straw, parent=arms['R']['elbow'], col=col)
    elif prop == 'bag':
        m_bag = make_mat(f'{p}bag', '#F472B6', roughness=0.48)
        make_rbox(f'{p}shopbag', (0.14, 0.32, 0.36), bevel=0.03, loc=(0.04, 0.0, -0.42), mat=m_bag, parent=arms['L']['elbow'], col=col)
    elif prop == 'phone':
        m_ph = make_mat(f'{p}ph', '#1E293B', roughness=0.2)
        m_scr = make_mat(f'{p}scr', '#7DD3FC', roughness=0.1, emission='#38BDF8', emission_strength=2.2)
        make_rbox(f'{p}phone', (0.11, 0.02, 0.20), bevel=0.01, loc=(0, -0.06, -0.25), rot=(-0.55, 0, 0), mat=m_ph, parent=arms['R']['elbow'], col=col)
        make_rbox(f'{p}phscr', (0.09, 0.01, 0.17), bevel=0.004, loc=(0, -0.072, -0.25), rot=(-0.55, 0, 0), mat=m_scr, parent=arms['R']['elbow'], col=col)

    return {'root': root, 'pelvis': pelvis, 'torso': torso, 'head': head, 'arms': arms, 'legs': legs, 'prop': prop}


def _animate_pedestrian_walk(ped, x0, y0, x1, y1, f_start=1, f_end=60, stride_hz=1.85, phase=0.0):
    """Smooth natural strolling walk cycle across frames 1..60."""
    dx, dy = x1 - x0, y1 - y0
    # Character faces -Y at rot_z = 0 -> heading toward (dx, dy) requires atan2(dx, -dy)
    rot_z = math.atan2(dx, -dy) if (abs(dx) + abs(dy)) > 1e-4 else 0.0

    for f in range(f_start, f_end + 1):
        u = (f - f_start) / max(1.0, float(f_end - f_start))
        t = (f - f_start) / 30.0
        wx = x0 + dx * u
        wy = y0 + dy * u
        cyc = 2.0 * math.pi * stride_hz * t + phase
        s = math.sin(cyc)
        bob = 0.028 * abs(math.sin(cyc))

        key_transform(ped['root'], f, loc=(wx, wy, 0.0), rot=(0.0, 0.0, rot_z))
        key_transform(ped['pelvis'], f, loc=(0.0, 0.0, 0.64 + bob), rot=(0.0, 0.0, 0.06 * s))
        key_transform(ped['head'], f, rot=(0.04 * math.sin(cyc * 0.5), 0.0, 0.08 * math.sin(cyc * 0.5 + 0.5)))

        # Legs swinging naturally
        key_transform(ped['legs']['L']['hip'], f, rot=(0.44 * s, 0.0, 0.0))
        key_transform(ped['legs']['R']['hip'], f, rot=(-0.44 * s, 0.0, 0.0))
        key_transform(ped['legs']['L']['knee'], f, rot=(max(0.0, -0.52 * s), 0.0, 0.0))
        key_transform(ped['legs']['R']['knee'], f, rot=(max(0.0, 0.52 * s), 0.0, 0.0))

        # Arms swinging (hold right arm up if holding boba or phone!)
        if ped['prop'] in ('boba', 'phone'):
            key_transform(ped['arms']['R']['shoulder'], f, rot=(-0.55 + 0.05 * s, 0.0, 0.0))
            key_transform(ped['arms']['R']['elbow'], f, rot=(-0.85, 0.0, 0.0))
        else:
            key_transform(ped['arms']['R']['shoulder'], f, rot=(0.36 * s, 0.0, 0.0))
            key_transform(ped['arms']['R']['elbow'], f, rot=(-0.18, 0.0, 0.0))

        key_transform(ped['arms']['L']['shoulder'], f, rot=(-0.36 * s, 0.0, 0.0))
        key_transform(ped['arms']['L']['elbow'], f, rot=(-0.18, 0.0, 0.0))


def _animate_pedestrian_idle(ped, x, y, rot_z=0.0, f_start=1, f_end=60, phase=0.0):
    """Lively standing/chatting idle animation near storefronts & cafes."""
    for f in range(f_start, f_end + 1):
        t = (f - f_start) / 30.0
        sw = math.sin(2.0 * math.pi * 0.9 * t + phase)
        nod = math.sin(2.0 * math.pi * 1.8 * t + phase)
        key_transform(ped['root'], f, loc=(x, y, 0.12), rot=(0.0, 0.0, rot_z))
        key_transform(ped['pelvis'], f, loc=(0.0, 0.0, 0.64 + 0.008 * abs(sw)))
        key_transform(ped['head'], f, rot=(0.08 * nod, 0.05 * sw, 0.10 * sw))
        if ped['prop'] == 'boba':
            key_transform(ped['arms']['R']['shoulder'], f, rot=(-0.62, 0.0, 0.0))
            key_transform(ped['arms']['R']['elbow'], f, rot=(-0.92, 0.0, 0.0))
        else:
            key_transform(ped['arms']['R']['shoulder'], f, rot=(-0.15 + 0.10 * nod, 0.0, 0.08))
            key_transform(ped['arms']['R']['elbow'], f, rot=(-0.35, 0.0, 0.0))
        key_transform(ped['arms']['L']['shoulder'], f, rot=(-0.10, 0.0, -0.06))
        key_transform(ped['arms']['L']['elbow'], f, rot=(-0.22, 0.0, 0.0))


def build_commercial_street(f_start=1, f_end=60):
    """Build the entire rich 3D Campus Commercial Walking Street with 8 shops, street props,
    overhead lights, archway, and 12 animated pedestrians walking on BOTH sides!"""
    col_ground = ensure_collection('Street_Ground')
    col_shops = ensure_collection('Street_Shops')
    col_props = ensure_collection('Street_Props_Atmosphere')
    col_peds = ensure_collection('Street_Pedestrians')

    _build_ground(col_ground)

    # ===== 5 RICH SHOPS ON LEFT SIDE (X < 0, facing +X, extending forward to Y=-7.4 for Eye-POV sky!) =====
    left_shops = [
        ('L0_FrontSnack', -7.4, '#FFEDD5', '#FB923C', '#EA580C', 'shop_snack.png', 'vsign_snack.png', 6.5),
        ('L1_MilkTea', -1.2, '#FFE4E6', '#FB7185', '#F43F5E', 'shop_milktea.png', 'vsign_milktea.png', 6.4),
        ('L2_24HStore', 5.0, '#E0F2FE', '#38BDF8', '#0284C7', 'shop_24h.png', 'vsign_24h.png', 6.9),
        ('L3_Bakery', 11.2, '#FEF3C7', '#F59E0B', '#D97706', 'shop_bakery.png', 'vsign_bakery.png', 6.2),
        ('L4_Cafe', 17.4, '#CCFBF1', '#14B8A6', '#0F766E', 'shop_cafe.png', 'vsign_cafe.png', 6.7),
    ]
    for name, yc, w_hex, t_hex, a_hex, hs, vs, h in left_shops:
        _build_shop_building(name, -1, yc, w_hex, t_hex, a_hex, hs, vs, height=h, col=col_shops)

    # ===== 5 RICH SHOPS ON RIGHT SIDE (X > 0, facing -X, extending forward to Y=-7.4 for Eye-POV sky!) =====
    right_shops = [
        ('R0_FrontCafe', -7.4, '#CCFBF1', '#14B8A6', '#0F766E', 'shop_cafe.png', 'vsign_cafe.png', 6.7),
        ('R1_BlindBox', -1.2, '#F3E8FF', '#A855F7', '#7C3AED', 'shop_blindbox.png', 'vsign_blindbox.png', 6.6),
        ('R2_Ramen', 5.0, '#FEE2E2', '#EF4444', '#B91C1C', 'shop_ramen.png', 'vsign_ramen.png', 7.1),
        ('R3_Snack', 11.2, '#FFEDD5', '#FB923C', '#EA580C', 'shop_snack.png', 'vsign_snack.png', 6.3),
        ('R4_Bookstore', 17.4, '#DBEAFE', '#3B82F6', '#2563EB', 'shop_book.png', 'vsign_lottery.png', 6.8),
    ]
    for name, yc, w_hex, t_hex, a_hex, hs, vs, h in right_shops:
        _build_shop_building(name, +1, yc, w_hex, t_hex, a_hex, hs, vs, height=h, col=col_shops)

    _build_street_props_and_atmosphere(col_props)

    # ===== 14 LIVELY ANIMATED PEDESTRIANS ON BOTH SIDES OF THE STREET! =====
    # Carefully positioned so BOTH sides have rich pedestrian traffic, AND colorful passersby
    # are clearly visible strolling behind Xiaojiu's left & right shoulders right inside Shot 01!
    walkers = [
        # (name, top, pants, hair, shoe, hstyle, prop, x0, y0, x1, y1, hz, phase)
        # Right-side foreground/midground pedestrians (strolling past Xiaojiu's right side in Shot 01!)
        ('Ped_R1_Boba', '#F472B6', '#334155', '#271A15', '#FFFFFF', 'ponytail', 'boba', 2.45, 3.6, 2.45, 1.4, 1.80, 0.2),
        ('Ped_R2_Cap', '#F59E0B', '#1E293B', '#18181B', '#EF4444', 'cap', 'backpack', 2.95, 5.2, 2.95, 7.6, 1.95, 1.4),
        ('Ped_R3_Bag', '#A78BFA', '#475569', '#3B1F16', '#F472B6', 'bob', 'bag', 1.75, 8.4, 1.75, 6.0, 1.75, 2.6),
        ('Ped_R4_Phone', '#10B981', '#1E293B', '#111827', '#FFFFFF', 'classic', 'phone', 2.40, 11.8, 2.40, 14.2, 1.70, 0.9),
        ('Ped_R5_Far', '#FB7185', '#334155', '#2E1A12', '#FACC15', 'ponytail', 'bag', 1.95, 17.5, 1.95, 15.0, 1.85, 2.1),

        # Mid-left & mid-right passersby (with comfortable walking lane spacing!)
        ('Ped_ML1_Red', '#EF4444', '#1E293B', '#18181B', '#FFFFFF', 'cap', 'boba', 0.35, 6.0, 0.35, 3.6, 1.85, 0.7),
        ('Ped_ML2_Yel', '#FACC15', '#334155', '#3B2314', '#0EA5E9', 'bob', 'bag', 1.35, 4.0, 1.35, 6.4, 1.75, 1.9),

        # Left-side pedestrians (making the left side of the commercial street equally lively!)
        ('Ped_L1_Phone', '#38BDF8', '#1E293B', '#18181B', '#FFFFFF', 'classic', 'phone', -1.85, 3.8, -1.85, 1.8, 1.75, 1.1),
        ('Ped_L2_Boba', '#FACC15', '#334155', '#3B2314', '#0EA5E9', 'bob', 'boba', -2.45, 5.4, -2.45, 7.8, 1.90, 2.3),
        ('Ped_L3_Cap', '#EF4444', '#1E293B', '#111827', '#FFFFFF', 'cap', 'backpack', -1.70, 10.4, -1.70, 8.2, 1.80, 0.5),
        ('Ped_L4_Bag', '#34D399', '#475569', '#271A15', '#F472B6', 'ponytail', 'bag', -2.30, 14.8, -2.30, 12.4, 1.85, 1.8),
        ('Ped_L5_Center', '#FB923C', '#1E293B', '#18181B', '#FFFFFF', 'classic', 'boba', -0.45, 12.6, -0.45, 10.2, 1.75, 2.9),
    ]
    for nm, top, pnt, hr, sh, hst, prp, x0, y0, x1, y1, hz, ph in walkers:
        ped = create_street_pedestrian(nm, top, pnt, hr, sh, hair_style=hst, prop=prp, col=col_peds)
        _animate_pedestrian_walk(ped, x0, y0, x1, y1, f_start=f_start, f_end=f_end, stride_hz=hz, phase=ph)

    # 2 Cute Friends Chatting on Right Sidewalk near Blind-Box / Ramen Shop (super lively!)
    f1 = create_street_pedestrian('Ped_ChatA', '#EC4899', '#334155', '#271A15', '#FFFFFF', hair_style='bob', prop='boba', col=col_peds)
    f2 = create_street_pedestrian('Ped_ChatB', '#6366F1', '#1E293B', '#18181B', '#FACC15', hair_style='cap', prop=None, col=col_peds)
    _animate_pedestrian_idle(f1, 3.65, 6.6, rot_z=math.radians(-140), f_start=f_start, f_end=f_end, phase=0.0)
    _animate_pedestrian_idle(f2, 3.65, 7.35, rot_z=math.radians(35), f_start=f_start, f_end=f_end, phase=1.6)
