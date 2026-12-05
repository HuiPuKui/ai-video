"""EP07 Bamboo Copter shared Blender 5.3 environments & designer-toy props:
- Bright sunny sky gradient world + fluffy low-poly clouds
- Clean rooftop stage with concrete floor, beveled parapet walls, silver safety railings & stylized city skyline
- Classic Yellow Bamboo Copter with spinning rotor, motion-blur disc & glowing red power switch
- Detachable Xiaojiu Wig + Ahoge + Bamboo Copter + glowing coral-red tension rings + white vertical speed streaks
- 1st-Person POV sky-blue hoodie sleeves & expressive vinyl hands (for Shot 01!)
- Cute Full-Wrap Silver Iron Safety Helmet + padded rim + chin strap + quick-release buckle + mounted Bamboo Copter (for Shot 02!)
"""
import math
import bpy
from b_utils import (
    hex_to_rgba,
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


def vis_tree(obj, frame, visible):
    key_visible(obj, frame, visible)
    for ch in obj.children:
        vis_tree(ch, frame, visible)


def setup_sunny_sky_world(scene, zenith='#3A96F5', horizon='#BDE2FF', ground='#9BB8D4', strength=1.15):
    """Crisp bright sunny blue sky gradient matching shot_01.jpg & shot_02.jpg!"""
    if not scene.world:
        scene.world = bpy.data.worlds.new('SunnySkyWorld')
    w = scene.world
    w.use_nodes = True
    nt = w.node_tree
    nodes, links = nt.nodes, nt.links
    nodes.clear()

    out = nodes.new('ShaderNodeOutputWorld')
    bg = nodes.new('ShaderNodeBackground')
    bg.inputs['Strength'].default_value = strength

    tc = nodes.new('ShaderNodeTexCoord')
    sep = nodes.new('ShaderNodeSeparateXYZ')
    ramp = nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.interpolation = 'B_SPLINE'
    e0 = ramp.color_ramp.elements[0]
    e0.position = 0.0
    e0.color = hex_to_rgba(ground, 1.0)
    e1 = ramp.color_ramp.elements[1]
    e1.position = 0.45
    e1.color = hex_to_rgba(zenith, 1.0)
    em = ramp.color_ramp.elements.new(0.06)
    em.color = hex_to_rgba(horizon, 1.0)

    links.new(tc.outputs['Generated'], sep.inputs['Vector'])
    links.new(sep.outputs['Z'], ramp.inputs['Fac'])
    links.new(ramp.outputs['Color'], bg.inputs['Color'])
    links.new(bg.outputs['Background'], out.inputs['Surface'])


def create_fluffy_cloud(name, loc=(0, 20, 10), scale=1.0, col=None):
    m_cloud = make_mat('EP07_Cloud', '#FFFFFF', roughness=0.82, emission='#F0F9FF', emission_strength=0.18)
    grp = make_empty(name, loc=loc, col=col)
    grp.scale = (scale, scale, scale)
    puffs = [
        (0.0, 0.0, 0.0, 1.15, (1.25, 0.9, 0.85)),
        (-1.1, 0.1, -0.15, 0.88, (1.1, 0.85, 0.80)),
        (1.15, -0.05, -0.18, 0.84, (1.1, 0.85, 0.78)),
        (-0.45, 0.05, 0.48, 0.76, (1.05, 0.85, 0.82)),
        (0.52, -0.08, 0.36, 0.70, (1.0, 0.82, 0.80)),
    ]
    for i, (px, py, pz, r, sc) in enumerate(puffs):
        sp = make_sphere(f'{name}_p{i}', r, scale=sc, loc=(px, py, pz), mat=m_cloud, parent=grp, col=col)
        sp.visible_shadow = False
    return grp


def _build_city_tower(name, loc, size, body_hex, win_hex, col=None):
    wx, wy, wz = size
    m_body = make_mat(f'EP07_Bldg_{body_hex}', body_hex, roughness=0.62, coat=0.06)
    m_trim = make_mat('EP07_BldgTrim', '#F1F5F9', roughness=0.52)
    m_win = make_mat(f'EP07_Win_{win_hex}', win_hex, roughness=0.22, metallic=0.35, coat=0.35)

    grp = make_empty(name, loc=loc, col=col)
    make_rbox(f'{name}_core', (wx, wy, wz), bevel=0.18, segments=2, loc=(0, 0, wz * 0.5), mat=m_body, parent=grp, col=col)
    make_rbox(f'{name}_roof', (wx * 1.03, wy * 1.03, 0.36), bevel=0.10, loc=(0, 0, wz + 0.12), mat=m_trim, parent=grp, col=col)
    # Clean architectural window bands on front (-Y) and sides
    n_floors = max(4, int(wz // 2.2))
    for i in range(n_floors):
        fz = 1.6 + i * ((wz - 2.6) / max(1, n_floors - 1))
        # Front horizontal/vertical window bars
        make_rbox(f'{name}_wf_{i}', (wx * 0.78, 0.12, 0.92), bevel=0.04, loc=(0, -wy * 0.5 - 0.01, fz), mat=m_win, parent=grp, col=col)
        make_rbox(f'{name}_wb_{i}', (wx * 0.78, 0.12, 0.92), bevel=0.04, loc=(0, wy * 0.5 + 0.01, fz), mat=m_win, parent=grp, col=col)
        make_rbox(f'{name}_wl_{i}', (0.12, wy * 0.76, 0.92), bevel=0.04, loc=(-wx * 0.5 - 0.01, 0, fz), mat=m_win, parent=grp, col=col)
        make_rbox(f'{name}_wr_{i}', (0.12, wy * 0.76, 0.92), bevel=0.04, loc=(wx * 0.5 + 0.01, 0, fz), mat=m_win, parent=grp, col=col)
    return grp


def create_rooftop_stage(name='RooftopStage', col=None, include_fg_rail=True):
    """Sunny clean designer-toy concrete rooftop + silver safety railing + surrounding city skyline."""
    p = name + '_'
    m_floor = make_mat(f'{p}floor', '#DCE3EC', roughness=0.72)
    m_floor_line = make_mat(f'{p}floor_line', '#C5D0DF', roughness=0.78)
    m_wall = make_mat(f'{p}wall', '#CBD5E1', roughness=0.64)
    m_cap = make_mat(f'{p}cap', '#E8EEF5', roughness=0.52, coat=0.08)
    m_metal = make_mat(f'{p}rail_metal', '#B8C4D4', roughness=0.24, metallic=0.86, coat=0.25)
    m_dark_m = make_mat(f'{p}dark_m', '#64748B', roughness=0.35, metallic=0.65)
    m_ac = make_mat(f'{p}ac', '#E2E8F0', roughness=0.58)

    root = make_empty(f'{p}root', (0, 0, 0), col=col)

    # Main rooftop deck (top surface strictly at Z = 0.0!)
    make_rbox(f'{p}deck', (10.4, 10.4, 0.80), bevel=0.06, loc=(0, 0, -0.40), mat=m_floor, parent=root, col=col)
    # Subtle expansion joint grid strips for depth cues
    for gx in (-2.4, 0.0, 2.4):
        make_rbox(f'{p}gx_{gx}', (0.045, 9.6, 0.008), bevel=0.002, loc=(gx, 0, 0.002), mat=m_floor_line, parent=root, col=col)
    for gy in (-2.4, 0.0, 2.4):
        make_rbox(f'{p}gy_{gy}', (9.6, 0.045, 0.008), bevel=0.002, loc=(0, gy, 0.002), mat=m_floor_line, parent=root, col=col)

    # Low beveled parapet walls on all 4 edges (height = 0.68m)
    pw_h = 0.68
    parapets = [
        ('back',  (0.0,  5.0, pw_h * 0.5), (10.4, 0.42, pw_h)),
        ('front', (0.0, -5.0, pw_h * 0.5), (10.4, 0.42, pw_h)),
        ('left',  (-5.0, 0.0, pw_h * 0.5), (0.42, 10.0, pw_h)),
        ('right', (5.0,  0.0, pw_h * 0.5), (0.42, 10.0, pw_h)),
    ]
    for side, loc, sz in parapets:
        make_rbox(f'{p}para_{side}', sz, bevel=0.05, loc=loc, mat=m_wall, parent=root, col=col)
        cap_sz = (sz[0] + 0.06, sz[1] + 0.06, 0.08)
        make_rbox(f'{p}cap_{side}', cap_sz, bevel=0.025, loc=(loc[0], loc[1], pw_h + 0.03), mat=m_cap, parent=root, col=col)

    # Back rooftop metallic safety railing (visible behind Xiaojiu in Shot 02!)
    for rz in (0.96, 1.18):
        make_cylinder(f'{p}brail_h_{rz}', 0.024, 0.024, 9.8, loc=(0, 4.92, rz), rot=(0, math.pi / 2, 0), mat=m_metal, parent=root, col=col)
    for px in (-4.4, -2.2, 0.0, 2.2, 4.4):
        make_cylinder(f'{p}bpost_{px}', 0.026, 0.026, 0.52, loc=(px, 4.92, 0.94), mat=m_metal, parent=root, col=col)

    # Left & Right side railings
    for sx, sname in ((-4.92, 'L'), (4.92, 'R')):
        make_cylinder(f'{p}srail_{sname}', 0.024, 0.024, 9.6, loc=(sx, 0, 1.05), rot=(math.pi / 2, 0, 0), mat=m_metal, parent=root, col=col)
        for py in (-3.6, -1.2, 1.2, 3.6):
            make_cylinder(f'{p}spost_{sname}_{py}', 0.025, 0.025, 0.44, loc=(sx, py, 0.90), mat=m_metal, parent=root, col=col)

    # Rooftop stair-access hut & AC unit off to far back-left for authentic rooftop framing
    make_rbox(f'{p}hut', (2.1, 1.9, 2.15), bevel=0.08, loc=(-3.5, 3.5, 1.075), mat=m_wall, parent=root, col=col)
    make_rbox(f'{p}hut_roof', (2.25, 2.05, 0.14), bevel=0.04, loc=(-3.5, 3.5, 2.20), mat=m_cap, parent=root, col=col)
    make_rbox(f'{p}ac1', (0.85, 0.48, 0.65), bevel=0.04, loc=(3.6, 3.8, 0.325), mat=m_ac, parent=root, col=col)
    make_cylinder(f'{p}ac_fan', 0.22, 0.22, 0.04, loc=(3.6, 3.54, 0.34), rot=(math.pi / 2, 0, 0), mat=m_dark_m, parent=root, col=col)

    # Optional foreground horizontal silver railing right in front of camera (for Shot 02 shallow-DOF bar!)
    fg_rail = make_empty(f'{p}fg_rail', (0, -1.65, 0.72), parent=root, col=col)
    if include_fg_rail:
        make_cylinder(f'{p}fg_bar', 0.042, 0.042, 4.6, loc=(0, 0, 0), rot=(0, math.pi / 2, 0), mat=m_metal, parent=fg_rail, col=col)
        for fx in (-1.35, 1.35):
            make_cylinder(f'{p}fg_post_{fx}', 0.032, 0.032, 0.95, loc=(fx, 0, -0.48), mat=m_metal, parent=fg_rail, col=col)

    # Stylized sunny city skyline ringing the rooftop (+Y background & flanks)
    towers = [
        ('T_L1', (-11.5, 18.0, -14.0), (5.2, 5.2, 24.0), '#E6EEF8', '#526580'),
        ('T_L2', (-6.8,  26.0, -16.0), (4.6, 4.6, 22.0), '#DCE7F5', '#5D7390'),
        ('T_L3', (-15.0, 12.0, -14.0), (5.0, 5.0, 21.0), '#F3ECE4', '#69788C'),
        ('T_R1', (10.8,  17.5, -14.0), (5.4, 5.4, 25.5), '#F2E5DD', '#617185'),
        ('T_R2', (6.4,   27.0, -16.0), (4.5, 4.5, 21.5), '#E2ECF7', '#546982'),
        ('T_R3', (15.5,  11.5, -14.0), (5.0, 5.0, 22.0), '#E8EEF5', '#566A84'),
        ('T_C1', (-1.8,  34.0, -18.0), (5.2, 5.2, 22.0), '#D7E5F5', '#6A829E'),
        ('T_C2', (3.6,   36.0, -18.0), (4.8, 4.8, 20.0), '#E5EDF7', '#667C96'),
        # Behind camera (-Y) so Shot 01 POV looking +Y and Shot 02 looking +Y both have rich skylines
        ('T_B1', (-9.5, -20.0, -14.0), (5.2, 5.2, 23.0), '#E6EEF8', '#586B82'),
        ('T_B2', (9.5,  -20.0, -14.0), (5.2, 5.2, 24.0), '#F0E6DF', '#5D7086'),
    ]
    for tname, tloc, tsz, bhex, whex in towers:
        _build_city_tower(f'{p}{tname}', tloc, tsz, bhex, whex, col=col)

    # Fluffy cartoon clouds floating in the sunny sky
    clouds = [
        create_fluffy_cloud(f'{p}cloud1', loc=(-6.5, 22.0, 9.2), scale=1.15, col=col),
        create_fluffy_cloud(f'{p}cloud2', loc=(6.8,  20.0, 10.6), scale=1.05, col=col),
        create_fluffy_cloud(f'{p}cloud3', loc=(0.8,  28.0, 13.5), scale=1.35, col=col),
        create_fluffy_cloud(f'{p}cloud4', loc=(-3.2, 16.0, 7.6), scale=0.68, col=col),
    ]
    return {'root': root, 'fg_rail': fg_rail, 'clouds': clouds}


def create_bamboo_copter(name='BambooCopter', scale=1.0, col=None, parent=None, loc=(0, 0, 0)):
    """Classic yellow designer-toy Bamboo Copter with beveled blades, translucent motion-blur disc & power LED."""
    p = name + '_'
    m_yel = make_mat(f'{p}yellow', '#FACC15', roughness=0.28, coat=0.38, coat_roughness=0.16)
    m_yel_dk = make_mat(f'{p}yellow_dk', '#EAB308', roughness=0.34, coat=0.28)
    m_metal = make_mat(f'{p}metal', '#CBD5E1', roughness=0.22, metallic=0.88)
    m_blur = make_mat(f'{p}blur_disc', '#FDE047', roughness=0.35, emission='#FDE047', emission_strength=0.95, alpha=0.14)
    m_led = make_mat(f'{p}led', '#FF3B4E', roughness=0.15, emission='#FF3B4E', emission_strength=4.5)

    root = make_empty(f'{p}root', loc=loc, parent=parent, col=col)
    root.scale = (scale, scale, scale)

    # Cute rounded suction base dome (sits at Z = 0.0)
    make_sphere(f'{p}base_dome', 0.072, scale=(1.0, 1.0, 0.58), loc=(0, 0, 0.018), mat=m_yel_dk, parent=root, col=col)
    make_cylinder(f'{p}base_ring', 0.074, 0.078, 0.022, loc=(0, 0, 0.008), mat=m_yel, parent=root, col=col)
    # Tiny glowing red switch button on front of base
    led = make_sphere(f'{p}switch_led', 0.016, loc=(0, -0.068, 0.026), mat=m_led, parent=root, col=col)
    # Central shaft
    make_cylinder(f'{p}shaft', 0.018, 0.016, 0.145, loc=(0, 0, 0.11), mat=m_yel, parent=root, col=col)
    make_cylinder(f'{p}collar', 0.026, 0.026, 0.018, loc=(0, 0, 0.178), mat=m_metal, parent=root, col=col)

    # Spinning rotor assembly (spin around local Z!)
    rotor = make_empty(f'{p}rotor', (0, 0, 0.195), parent=root, col=col)
    make_sphere(f'{p}hub', 0.032, scale=(1.0, 1.0, 0.78), loc=(0, 0, 0.006), mat=m_yel_dk, parent=rotor, col=col)
    for bi, sx in enumerate((1, -1)):
        # Sleek airfoil-like beveled paddle blade
        make_rbox(
            f'{p}blade_{bi}', (0.215, 0.044, 0.013), bevel=0.005, segments=2,
            loc=(sx * 0.118, 0, 0.004), rot=(sx * 0.18, 0, 0),
            mat=m_yel, parent=rotor, col=col,
        )
    # Translucent spinning motion-blur disc (scaled up when rotor hits high RPM!)
    blur_disc = make_cylinder(f'{p}blur_disc', 0.228, 0.228, 0.006, segments=36, loc=(0, 0, 0.004), mat=m_blur, parent=rotor, col=col)
    blur_disc.visible_shadow = False

    return {'root': root, 'rotor': rotor, 'blur_disc': blur_disc, 'led': led}


def create_flying_wig_unit(name='FlyingWig', col=None):
    """Standalone detachable Xiaojiu Hair + iconic Ahoge + Bamboo Copter + Red Tension Rings + Speed Lines!
    Matches shot_01.jpg & shot_02.jpg 1:1.
    """
    p = name + '_'
    m_hair = make_mat(f'{p}hair', '#151926', roughness=0.34, coat=0.30, coat_roughness=0.20)
    m_ring = make_mat(f'{p}red_ring', '#FF4D5A', roughness=0.20, emission='#FF3B4E', emission_strength=3.8, alpha=0.88)
    m_streak = make_mat(f'{p}streak', '#FFFFFF', roughness=0.20, emission='#FFFFFF', emission_strength=1.8, alpha=0.78)

    root = make_empty(f'{p}root', (0, 0, 0), col=col)
    # Exact Xiaojiu v4 hair geometry (same coordinates as rig_xiaojiu_v4.py hair_grp!)
    hair = make_empty(f'{p}hair', (0, 0, 0), parent=root, col=col)
    make_rbox(f'{p}hair_crown', (0.575, 0.535, 0.25), bevel=0.12, segments=4, loc=(0, 0.025, 0.165), mat=m_hair, parent=hair, col=col)
    make_rbox(f'{p}hair_back', (0.565, 0.24, 0.34), bevel=0.10, segments=3, loc=(0, 0.175, 0.015), mat=m_hair, parent=hair, col=col)
    for side, sx in (('L', 1), ('R', -1)):
        make_rbox(f'{p}sideburn_{side}', (0.075, 0.16, 0.22), bevel=0.032, loc=(sx * 0.268, 0.04, 0.04), mat=m_hair, parent=hair, col=col)
    # Clean designer-toy Xiaojiu bangs + iconic tall ahoge (no spiky dangling strands!)
    make_rbox(f'{p}fringe_L', (0.30, 0.082, 0.135), bevel=0.038, loc=(-0.10, -0.225, 0.140), rot=(0.18, 0.14, 0.06), mat=m_hair, parent=hair, col=col)
    make_rbox(f'{p}fringe_R', (0.25, 0.082, 0.125), bevel=0.038, loc=(0.15, -0.222, 0.136), rot=(0.18, -0.18, -0.08), mat=m_hair, parent=hair, col=col)
    make_rbox(f'{p}fringe_center', (0.14, 0.072, 0.120), bevel=0.030, loc=(0.035, -0.238, 0.115), rot=(0.22, -0.20, -0.04), mat=m_hair, parent=hair, col=col)
    make_torus_arc(f'{p}ahoge', 0.105, 0.030, -0.25, math.pi * 0.92, major_seg=18, loc=(0.02, -0.05, 0.320), rot=(math.pi * 0.45, 0.15, 0.35), mat=m_hair, parent=hair, col=col)

    # Bamboo Copter perched cleanly on top of the hair crown!
    copter = create_bamboo_copter(f'{p}copter', scale=1.28, col=col, parent=root, loc=(0.0, 0.0, 0.295))

    # 2 Glowing Concentric Red Tension Rings cleanly BELOW the wig (signature shot_01.jpg look!)
    rings_grp = make_empty(f'{p}rings', (0, 0, -0.29), parent=root, col=col)
    r_out = make_torus_arc(f'{p}ring_out', 0.25, 0.015, 0, math.pi * 2.0, major_seg=36, loc=(0, 0, 0.0), mat=m_ring, parent=rings_grp, col=col)
    r_in = make_torus_arc(f'{p}ring_in', 0.145, 0.012, 0, math.pi * 2.0, major_seg=32, loc=(0, 0, 0.02), mat=m_ring, parent=rings_grp, col=col)
    r_out.visible_shadow = False
    r_in.visible_shadow = False

    # Vertical comic speed streaks trailing below the flying wig
    streaks_grp = make_empty(f'{p}streaks', (0, 0, -0.34), parent=root, col=col)
    streak_specs = [
        (-0.28, -0.05, -0.10, 0.42),
        (-0.19,  0.04, -0.22, 0.56),
        (-0.10, -0.06, -0.15, 0.48),
        ( 0.00,  0.02, -0.28, 0.62),
        ( 0.11, -0.05, -0.18, 0.52),
        ( 0.20,  0.04, -0.24, 0.54),
        ( 0.29, -0.04, -0.08, 0.40),
    ]
    for si, (sx, sy, sz, sh) in enumerate(streak_specs):
        st = make_cylinder(f'{p}st_{si}', r1=0.002, r2=0.0085, depth=sh, segments=8, loc=(sx, sy, sz), mat=m_streak, parent=streaks_grp, col=col)
        st.visible_shadow = False

    return {'root': root, 'hair': hair, 'copter': copter, 'rings': rings_grp, 'streaks': streaks_grp}


def create_pov_hands(name='POVHands', col=None, parent=None):
    """Cute 1st-Person POV sky-blue hoodie sleeves + ribbed white cuffs + 5-finger designer-toy hands (shot_01.jpg!)."""
    p = name + '_'
    m_skin = make_mat(f'{p}skin', '#F6C9AA', roughness=0.45, sss=0.25, coat=0.06)
    m_hoodie = make_mat(f'{p}hoodie', '#38B6F6', roughness=0.50, coat=0.08)
    m_white = make_mat(f'{p}white', '#F8FAFC', roughness=0.44, coat=0.08)

    root = make_empty(f'{p}root', (0, 0, 0), parent=parent, col=col)
    hands = {}
    for side, sx in (('L', -1), ('R', 1)):
        # In camera-local space: -X is screen-left, +X is screen-right, +Y is screen-up, -Z is forward!
        piv = make_empty(f'{p}arm_{side}', (sx * 0.28, -0.26, -0.58), parent=root, col=col)
        # Forearm sleeve extending down-back along -Y / +Z
        make_cylinder(f'{p}sleeve_{side}', 0.082, 0.072, 0.36, bevel=0.015, loc=(0, -0.22, 0.08), rot=(0.35, 0, 0), mat=m_hoodie, parent=piv, col=col)
        # Ribbed white cuff
        make_cylinder(f'{p}cuff_{side}', 0.074, 0.068, 0.068, bevel=0.012, loc=(0, -0.055, 0.015), rot=(0.35, 0, 0), mat=m_white, parent=piv, col=col)
        # Plump palm facing forward (-Z) / up (+Y)
        make_rbox(f'{p}palm_{side}', (0.125, 0.125, 0.058), bevel=0.026, segments=3, loc=(0, 0.045, -0.015), mat=m_skin, parent=piv, col=col)
        # 4 chubby splayed fingers reaching upward (+Y)
        finger_specs = [
            (-0.044, 0.118, 0.019, 0.052,  0.14),
            (-0.015, 0.132, 0.020, 0.062,  0.04),
            ( 0.016, 0.128, 0.019, 0.058, -0.05),
            ( 0.044, 0.114, 0.017, 0.046, -0.14),
        ]
        for fi, (fx, fy, fr, fl, frot) in enumerate(finger_specs):
            make_capsule(
                f'{p}f_{side}_{fi}', fr, fl,
                loc=(fx * (-sx), fy, -0.016),
                rot=(math.pi * 0.5, 0, frot * (-sx)),
                mat=m_skin, parent=piv, col=col,
            )
        # Cute thumb pointing inward toward screen center
        make_capsule(
            f'{p}thumb_{side}', 0.021, 0.052,
            loc=(-sx * 0.074, 0.058, -0.010),
            rot=(math.pi * 0.5, 0, sx * 0.72),
            mat=m_skin, parent=piv, col=col,
        )
        hands[side] = piv
    return {'root': root, 'L': hands['L'], 'R': hands['R']}


def create_iron_helmet(name='IronHelmet', col=None, parent=None, loc=(0, 0, 0)):
    """Cute full-wrap brushed-silver cartoon iron safety helmet + padded rim + chin strap + buckle + mounted Bamboo Copter!
    Zero gore, 100% toy-comedy aesthetic; wraps Xiaojiu's entire rounded head cleanly.
    """
    p = name + '_'
    m_steel = make_mat(f'{p}steel', '#CFD8E3', roughness=0.22, metallic=0.88, coat=0.32, coat_roughness=0.14)
    m_steel_dk = make_mat(f'{p}steel_dk', '#64748B', roughness=0.30, metallic=0.82)
    m_pad = make_mat(f'{p}pad', '#1E293B', roughness=0.65)
    m_strap = make_mat(f'{p}strap', '#334155', roughness=0.72)
    m_buckle = make_mat(f'{p}buckle', '#EF4444', roughness=0.26, coat=0.40)
    m_gold = make_mat(f'{p}gold', '#FACC15', roughness=0.22, metallic=0.78, emission='#FACC15', emission_strength=0.4)

    root = make_empty(f'{p}root', loc=loc, parent=parent, col=col)

    # Full-wrap rounded metallic dome shell (fits snugly around Xiaojiu's 0.54 x 0.50 x 0.47 head, leaving cute face window open!)
    # Top crown dome
    make_rbox(f'{p}crown', (0.61, 0.57, 0.28), bevel=0.14, segments=4, loc=(0, 0.015, 0.16), mat=m_steel, parent=root, col=col)
    # Full back & lower wrap shell
    make_rbox(f'{p}back', (0.60, 0.30, 0.44), bevel=0.12, segments=4, loc=(0, 0.165, -0.01), mat=m_steel, parent=root, col=col)
    # Thick protective side cheek guards wrapping both sides of the head
    for side, sx in (('L', 1), ('R', -1)):
        make_rbox(f'{p}cheek_{side}', (0.105, 0.44, 0.36), bevel=0.045, segments=3, loc=(sx * 0.275, 0.04, -0.01), mat=m_steel, parent=root, col=col)
        # Cute circular side ear-lock dial hub
        make_cylinder(f'{p}hub_{side}', 0.072, 0.072, 0.042, bevel=0.010, loc=(sx * 0.325, 0.02, -0.02), rot=(0, math.pi / 2, 0), mat=m_steel_dk, parent=root, col=col)
        make_cylinder(f'{p}bolt_{side}', 0.032, 0.032, 0.056, bevel=0.006, loc=(sx * 0.335, 0.02, -0.02), rot=(0, math.pi / 2, 0), mat=m_gold, parent=root, col=col)

    # Padded dark-navy face opening trim / forehead brow bumper
    make_rbox(f'{p}brow_pad', (0.52, 0.085, 0.072), bevel=0.028, loc=(0, -0.255, 0.135), mat=m_pad, parent=root, col=col)
    # Chunky silver visor brim rim above forehead
    make_rbox(f'{p}brim', (0.56, 0.12, 0.042), bevel=0.018, loc=(0, -0.285, 0.178), rot=(0.14, 0, 0), mat=m_steel_dk, parent=root, col=col)
    # Cute decorative rivet bolts across the front forehead band
    for rx in (-0.18, -0.09, 0.0, 0.09, 0.18):
        make_sphere(f'{p}rivet_{rx}', 0.016, loc=(rx, -0.275, 0.215), mat=m_steel_dk, parent=root, col=col)

    # Heavy-duty Chin Strap + Red Quick-Release Safety Buckle under chin!
    strap_grp = make_empty(f'{p}chin_strap', (0, 0, 0), parent=root, col=col)
    # U-shaped strap looping from left cheek under chin to right cheek
    make_torus_arc(
        f'{p}strap_arc', major_r=0.255, minor_r=0.024,
        arc_start=math.pi * 1.06, arc_end=math.pi * 1.94, major_seg=28,
        loc=(0, -0.10, -0.03), rot=(math.pi * 0.36, 0, 0),
        mat=m_strap, parent=strap_grp, col=col,
    )
    # Bright red buckle right under chin!
    make_rbox(f'{p}buckle', (0.092, 0.054, 0.058), bevel=0.014, loc=(0, -0.205, -0.245), rot=(0.35, 0, 0), mat=m_buckle, parent=strap_grp, col=col)
    make_rbox(f'{p}buckle_btn', (0.042, 0.062, 0.028), bevel=0.008, loc=(0, -0.210, -0.245), rot=(0.35, 0, 0), mat=m_gold, parent=strap_grp, col=col)

    # Reinforced top mounting collar + Yellow Bamboo Copter bolted onto helmet crown!
    make_cylinder(f'{p}top_mount', 0.095, 0.115, 0.048, bevel=0.010, loc=(0, 0.0, 0.305), mat=m_steel_dk, parent=root, col=col)
    copter = create_bamboo_copter(f'{p}copter', scale=1.22, col=col, parent=root, loc=(0, 0.0, 0.325))

    return {'root': root, 'strap': strap_grp, 'copter': copter}


def create_swirl_eyes_overlay(head_sq, name='SwirlEyes', col=None):
    """Cute comic black-and-white spiral dizzy eyes ('蚊香眼') matching shot_03.jpg!"""
    p = name + '_'
    hz = 0.235
    m_w = make_mat(f'{p}white', '#FFFFFF', roughness=0.14, emission='#FFFFFF', emission_strength=0.25)
    m_k = make_mat(f'{p}black', '#0F172A', roughness=0.25)

    grp = make_empty(f'{p}root', (0, 0, 0), parent=head_sq, col=col)
    spinners = []
    for side, sx in (('L', 1), ('R', -1)):
        eg = make_empty(f'{p}eye_{side}', (sx * 0.116, -0.272, hz - 0.015), parent=grp, col=col)
        # White circular backing disc
        make_cylinder(f'{p}disc_{side}', 0.068, 0.068, 0.014, segments=28, loc=(0, 0.004, 0), rot=(math.pi * 0.5, 0, 0), mat=m_w, parent=eg, col=col)
        # Spinning spiral rings (3 nested open arcs forming iconic spiral!)
        sp = make_empty(f'{p}spin_{side}', (0, -0.006, 0), parent=eg, col=col)
        for ri, (rad, a0, a1) in enumerate(((0.056, 0.2, math.pi * 1.75), (0.036, 0.9, math.pi * 2.45), (0.017, 1.8, math.pi * 3.15))):
            make_torus_arc(
                f'{p}arc_{side}_{ri}', major_r=rad, minor_r=0.0055,
                arc_start=a0, arc_end=a1, major_seg=22, minor_seg=8,
                loc=(0, 0, 0), rot=(math.pi * 0.5, 0, 0),
                mat=m_k, parent=sp, col=col,
            )
        spinners.append(sp)
    return {'root': grp, 'spinners': spinners}


def create_vortex_ribbons(name='VortexRibbons', col=None, parent=None):
    """4 sleek translucent white tornado wind ribbons swirling around Xiaojiu (shot_03.jpg!)."""
    p = name + '_'
    m_wind = make_mat(f'{p}wind', '#FFFFFF', roughness=0.25, emission='#E0F2FE', emission_strength=0.75, alpha=0.42)
    root = make_empty(f'{p}root', (0, 0, 0), parent=parent, col=col)
    bands = []
    specs = [
        (0.56, 0.022, 0.35, 0.08, 0.0,  math.pi * 1.45),
        (0.68, 0.026, 0.78, -0.10, 1.6, math.pi * 1.55),
        (0.76, 0.028, 1.18, 0.12, 3.1,  math.pi * 1.50),
        (0.64, 0.022, 1.62, -0.08, 4.7, math.pi * 1.40),
    ]
    for bi, (rad, tube, zpos, tilt, phase, span) in enumerate(specs):
        piv = make_empty(f'{p}piv_{bi}', (0, 0, zpos), rot=(tilt, 0, phase), parent=root, col=col)
        arc = make_torus_arc(
            f'{p}arc_{bi}', major_r=rad, minor_r=tube,
            arc_start=0.0, arc_end=span, major_seg=36, minor_seg=8,
            loc=(0, 0, 0), mat=m_wind, parent=piv, col=col,
        )
        arc.scale = (1.0, 1.0, 2.2)  # Ribbon-flat profile!
        arc.visible_shadow = False
        bands.append(piv)
    return {'root': root, 'bands': bands}


def create_rooftop_flying_props(name='FlyProps', col=None):
    """Exact iconic flying props from shot_03.jpg: Red Hardcover Book, Cyan Water Bottle, Green Plastic Stool!"""
    p = name + '_'
    m_red = make_mat(f'{p}red', '#EF4444', roughness=0.38, coat=0.20)
    m_pages = make_mat(f'{p}pages', '#F8FAFC', roughness=0.72)
    m_cyan = make_mat(f'{p}cyan', '#06B6D4', roughness=0.26, coat=0.35)
    m_cap = make_mat(f'{p}cap', '#1E293B', roughness=0.35)
    m_green = make_mat(f'{p}green', '#4ADE80', roughness=0.40, coat=0.18)

    # 1. Red Hardcover Book
    book = make_empty(f'{p}book', (0, 0, 0), col=col)
    make_rbox(f'{p}book_cov', (0.26, 0.34, 0.055), bevel=0.012, loc=(0, 0, 0), mat=m_red, parent=book, col=col)
    make_rbox(f'{p}book_pg', (0.23, 0.31, 0.042), bevel=0.004, loc=(0.015, 0, 0), mat=m_pages, parent=book, col=col)

    # 2. Cyan Sports Water Bottle
    bottle = make_empty(f'{p}bottle', (0, 0, 0), col=col)
    make_cylinder(f'{p}bot_body', 0.068, 0.068, 0.24, bevel=0.016, loc=(0, 0, 0), mat=m_cyan, parent=bottle, col=col)
    make_cylinder(f'{p}bot_neck', 0.044, 0.052, 0.045, bevel=0.008, loc=(0, 0, 0.135), mat=m_cap, parent=bottle, col=col)
    make_cylinder(f'{p}bot_spout', 0.022, 0.022, 0.032, bevel=0.005, loc=(0, 0, 0.168), mat=m_cap, parent=bottle, col=col)

    # 3. Cute Green 4-Legged Plastic Stool
    stool = make_empty(f'{p}stool', (0, 0, 0), col=col)
    make_cylinder(f'{p}st_seat', 0.18, 0.17, 0.052, bevel=0.016, loc=(0, 0, 0.15), mat=m_green, parent=stool, col=col)
    for li, ang in enumerate((0.4, 1.97, 3.54, 5.11)):
        lx, ly = 0.115 * math.cos(ang), 0.115 * math.sin(ang)
        make_cylinder(
            f'{p}st_leg_{li}', 0.022, 0.026, 0.32, bevel=0.006,
            loc=(lx, ly, -0.01), rot=(-0.18 * math.sin(ang), 0.18 * math.cos(ang), 0),
            mat=m_green, parent=stool, col=col,
        )

    return {'book': book, 'bottle': bottle, 'stool': stool}


def create_bystander_window_stage(name='WindowStage', col=None):
    """Cozy interior wall + wide sunny window opening + potted plant + smartphone with glowing REC dot for Shot 03B!"""
    p = name + '_'
    m_wall = make_mat(f'{p}wall', '#F1F5F9', roughness=0.68)
    m_frame = make_mat(f'{p}frame', '#94A3B8', roughness=0.32, metallic=0.55)
    m_sill = make_mat(f'{p}sill', '#E2E8F0', roughness=0.50)
    m_pot = make_mat(f'{p}pot', '#EA580C', roughness=0.55)
    m_plant = make_mat(f'{p}plant', '#22C55E', roughness=0.45)
    m_phone = make_mat(f'{p}phone', '#0F172A', roughness=0.22, metallic=0.65)
    m_scr = make_mat(f'{p}scr', '#1E293B', roughness=0.15, emission='#38BDF8', emission_strength=0.45)
    m_rec = make_mat(f'{p}rec', '#EF4444', roughness=0.15, emission='#FF2233', emission_strength=6.5)

    root = make_empty(f'{p}root', (0, 0, 0), col=col)
    # Interior floor & framing wall around a wide open window (opening X in [-1.5, 1.5], Z in [0.95, 2.55], at Y = 1.25)
    make_rbox(f'{p}floor', (6.0, 4.0, 0.2), bevel=0.02, loc=(0, -0.5, -0.1), mat=m_sill, parent=root, col=col)
    # Wall bottom, top, left, right around window opening
    make_rbox(f'{p}w_bot', (6.4, 0.26, 0.96), bevel=0.02, loc=(0, 1.25, 0.48), mat=m_wall, parent=root, col=col)
    make_rbox(f'{p}w_top', (6.4, 0.26, 1.60), bevel=0.02, loc=(0, 1.25, 3.35), mat=m_wall, parent=root, col=col)
    make_rbox(f'{p}w_l',   (1.8, 0.26, 2.00), bevel=0.02, loc=(-2.4, 1.25, 1.75), mat=m_wall, parent=root, col=col)
    make_rbox(f'{p}w_r',   (1.8, 0.26, 2.00), bevel=0.02, loc=( 2.4, 1.25, 1.75), mat=m_wall, parent=root, col=col)
    # Window sill & sleek metallic window frame
    make_rbox(f'{p}sill', (3.3, 0.42, 0.08), bevel=0.02, loc=(0, 1.22, 0.96), mat=m_sill, parent=root, col=col)
    make_rbox(f'{p}fr_t', (3.1, 0.14, 0.07), bevel=0.01, loc=(0, 1.25, 2.55), mat=m_frame, parent=root, col=col)
    make_rbox(f'{p}fr_l', (0.07, 0.14, 1.62), bevel=0.01, loc=(-1.50, 1.25, 1.75), mat=m_frame, parent=root, col=col)
    make_rbox(f'{p}fr_r', (0.07, 0.14, 1.62), bevel=0.01, loc=( 1.50, 1.25, 1.75), mat=m_frame, parent=root, col=col)
    # Cute mini potted plant on left corner of windowsill
    make_cylinder(f'{p}pot', 0.075, 0.095, 0.14, bevel=0.01, loc=(-1.18, 1.15, 1.07), mat=m_pot, parent=root, col=col)
    make_sphere(f'{p}cactus', 0.082, scale=(0.85, 0.85, 1.35), loc=(-1.18, 1.15, 1.20), mat=m_plant, parent=root, col=col)

    # Smartphone prop with glowing red REC indicator!
    phone = make_empty(f'{p}phone', (0, 0, 0), col=col)
    make_rbox(f'{p}ph_body', (0.135, 0.018, 0.255), bevel=0.014, loc=(0, 0, 0), mat=m_phone, parent=phone, col=col)
    make_rbox(f'{p}ph_scr', (0.116, 0.008, 0.224), bevel=0.006, loc=(0, -0.009, 0), mat=m_scr, parent=phone, col=col)
    rec_dot = make_sphere(f'{p}rec_dot', 0.016, scale=(1.0, 0.4, 1.0), loc=(-0.032, -0.015, 0.078), mat=m_rec, parent=phone, col=col)
    rec_dot.visible_shadow = False

    return {'root': root, 'phone': phone, 'rec_dot': rec_dot}


def create_coaxial_copter(name='CoaxialCopter', scale=1.22, col=None, parent=None, loc=(0, 0, 0)):
    """Double-layer counter-rotating yellow Bamboo Copter for Shot 04 (matching shot_04.jpg!)."""
    p = name + '_'
    m_yel = make_mat(f'{p}yellow', '#FACC15', roughness=0.28, coat=0.38)
    m_yel_dk = make_mat(f'{p}yellow_dk', '#EAB308', roughness=0.34, coat=0.28)
    m_metal = make_mat(f'{p}metal', '#CBD5E1', roughness=0.22, metallic=0.88)
    m_blur = make_mat(f'{p}blur', '#FDE047', roughness=0.35, emission='#FDE047', emission_strength=1.0, alpha=0.14)
    m_led = make_mat(f'{p}led', '#FF3B4E', roughness=0.15, emission='#FF3B4E', emission_strength=4.8)

    root = make_empty(f'{p}root', loc=loc, parent=parent, col=col)
    root.scale = (scale, scale, scale)

    make_sphere(f'{p}base_dome', 0.072, scale=(1.0, 1.0, 0.58), loc=(0, 0, 0.018), mat=m_yel_dk, parent=root, col=col)
    make_cylinder(f'{p}base_ring', 0.074, 0.078, 0.022, loc=(0, 0, 0.008), mat=m_yel, parent=root, col=col)
    make_sphere(f'{p}led', 0.016, loc=(0, -0.068, 0.026), mat=m_led, parent=root, col=col)
    make_cylinder(f'{p}shaft_low', 0.018, 0.016, 0.14, loc=(0, 0, 0.10), mat=m_yel, parent=root, col=col)

    # Lower rotor layer (`z = 0.175`)
    rotor_lo = make_empty(f'{p}rotor_lo', (0, 0, 0.175), parent=root, col=col)
    make_sphere(f'{p}hub_lo', 0.032, scale=(1.0, 1.0, 0.78), loc=(0, 0, 0.004), mat=m_yel_dk, parent=rotor_lo, col=col)
    for bi, sx in enumerate((1, -1)):
        make_rbox(f'{p}bl_lo_{bi}', (0.215, 0.044, 0.013), bevel=0.005, loc=(sx * 0.118, 0, 0.004), rot=(sx * 0.18, 0, 0), mat=m_yel, parent=rotor_lo, col=col)
    blur_lo = make_cylinder(f'{p}blur_lo', 0.228, 0.228, 0.006, segments=32, loc=(0, 0, 0.004), mat=m_blur, parent=rotor_lo, col=col)
    blur_lo.visible_shadow = False

    # Upper snap-on counter-rotating rotor assembly (`upper_grp` pops onto shaft at f 34!)
    upper_grp = make_empty(f'{p}upper_grp', (0, 0, 0.18), parent=root, col=col)
    make_cylinder(f'{p}shaft_hi', 0.015, 0.015, 0.115, loc=(0, 0, 0.055), mat=m_metal, parent=upper_grp, col=col)
    rotor_hi = make_empty(f'{p}rotor_hi', (0, 0, 0.115), parent=upper_grp, col=col)
    make_sphere(f'{p}hub_hi', 0.030, scale=(1.0, 1.0, 0.78), loc=(0, 0, 0.004), mat=m_yel_dk, parent=rotor_hi, col=col)
    for bi, sx in enumerate((1, -1)):
        make_rbox(f'{p}bl_hi_{bi}', (0.215, 0.044, 0.013), bevel=0.005, loc=(sx * 0.118, 0, 0.004), rot=(-sx * 0.18, 0, 0), mat=m_yel, parent=rotor_hi, col=col)
    blur_hi = make_cylinder(f'{p}blur_hi', 0.228, 0.228, 0.006, segments=32, loc=(0, 0, 0.004), mat=m_blur, parent=rotor_hi, col=col)
    blur_hi.visible_shadow = False

    return {'root': root, 'rotor_lo': rotor_lo, 'blur_lo': blur_lo, 'upper_grp': upper_grp, 'rotor_hi': rotor_hi, 'blur_hi': blur_hi}


def create_dizzy_stars(name='DizzyStars', col=None, parent=None, loc=(0, 0, 0.56)):
    """3 cute glowing cartoon gold stars orbiting Xiaojiu's helmet during dizzy landing!"""
    p = name + '_'
    m_star = make_mat(f'{p}gold', '#FDE047', roughness=0.18, emission='#FACC15', emission_strength=3.2)
    root = make_empty(f'{p}root', loc=loc, parent=parent, col=col)
    for si in range(3):
        ang = si * (2.0 * math.pi / 3.0)
        sg = make_empty(f'{p}s_{si}', (0.34 * math.cos(ang), 0.34 * math.sin(ang), 0.03 * math.sin(ang * 2)), parent=root, col=col)
        make_rbox(f'{p}sv_{si}', (0.028, 0.028, 0.105), bevel=0.008, mat=m_star, parent=sg, col=col)
        make_rbox(f'{p}sh_{si}', (0.105, 0.028, 0.028), bevel=0.008, mat=m_star, parent=sg, col=col)
        make_rbox(f'{p}sd_{si}', (0.028, 0.105, 0.028), bevel=0.008, mat=m_star, parent=sg, col=col)
    return {'root': root}


def create_mach_boom_fx(name='MachBoomFX', col=None):
    """Upgraded V3 2.6 Mach Sonic Boom FX (zero weird yellow side springs!):
    - Crisp translucent white Prandtl-Glauert conical Mach Vapor Cloud + expanding white shockwave halos above head
    - Glowing cyan downwash typhoon curtain flaring downward to rooftop floor
    - 12 faceted low-poly debris rocks + glittering shattered cyan glass shards blasting toward camera!
    """
    p = name + '_'
    m_vapor = make_mat(f'{p}vapor', '#FFFFFF', roughness=0.22, emission='#E0F2FE', emission_strength=1.45, alpha=0.42)
    m_vapor_ring = make_mat(f'{p}vring', '#FFFFFF', roughness=0.14, emission='#FFFFFF', emission_strength=3.2, alpha=0.82)
    m_sonic = make_mat(f'{p}sonic', '#BAE6FD', roughness=0.14, emission='#7DD3FC', emission_strength=3.8, alpha=0.72)
    m_wind = make_mat(f'{p}wind', '#22D3EE', roughness=0.28, emission='#06B6D4', emission_strength=1.65, alpha=0.22)
    m_rock = make_mat(f'{p}rock', '#94A3B8', roughness=0.72)
    m_glass = make_mat(f'{p}glass', '#E0F2FE', roughness=0.06, emission='#BAE6FD', emission_strength=1.8, alpha=0.75)

    root = make_empty(f'{p}root', (0, 0, 0), col=col)

    # 1. Iconic White Prandtl-Glauert Mach Vapor Cone + Crisp Concentric White Shockwave Rings (`Z = 1.72`)
    mach_grp = make_empty(f'{p}mach_grp', (0, 0, 1.72), parent=root, col=col)
    cone = make_cylinder(f'{p}vapor_cone', 0.92, 0.16, 0.52, segments=32, loc=(0, 0, 0.10), mat=m_vapor, parent=mach_grp, col=col)
    cone.visible_shadow = False
    for ri, (rad, thick, zoff) in enumerate(((0.50, 0.022, 0.24), (0.82, 0.026, 0.06), (1.16, 0.020, -0.08))):
        vr = make_torus_arc(f'{p}vr_{ri}', rad, thick, 0, math.pi * 2.0, major_seg=40, loc=(0, 0, zoff), mat=m_vapor_ring, parent=mach_grp, col=col)
        vr.visible_shadow = False

    # 2. Horizontal Expanding Supersonic Air Shockwave Disks (replaces old yellow side springs!)
    sonic_grp = make_empty(f'{p}sonic_grp', (0, 0, 1.70), parent=root, col=col)
    for wi, (rad, thick, zoff) in enumerate(((1.05, 0.018, 0.08), (1.42, 0.014, -0.02))):
        sr = make_torus_arc(f'{p}sw_{wi}', rad, thick, 0, math.pi * 2.0, major_seg=44, loc=(0, 0, zoff), mat=m_sonic, parent=sonic_grp, col=col)
        sr.visible_shadow = False

    # 3. Glowing Cyan 182 m/s Typhoon Downwash Curtain seated cleanly behind shoulders
    wind_grp = make_empty(f'{p}wind_grp', (0, 0, 0.0), parent=root, col=col)
    wcone = make_cylinder(f'{p}wind_cone', 1.55, 0.38, 1.55, segments=28, loc=(0, 0.28, 0.78), mat=m_wind, parent=wind_grp, col=col)
    wcone.visible_shadow = False
    gring = make_torus_arc(f'{p}ground_ring', 1.48, 0.075, 0, math.pi * 2.0, major_seg=36, loc=(0, 0, 0.05), mat=m_wind, parent=wind_grp, col=col)
    gring.visible_shadow = False

    # 4. 12 Faceted Debris Rocks + Shattered Glass Shards blasting radially outward toward low camera!
    rocks = []
    rock_seeds = [
        (-0.75, -0.35, 0.35, 0.09, False), (0.82, -0.40, 0.42, 0.10, True),
        (-1.05, -0.85, 0.58, 0.12, True),  (1.10, -0.95, 0.28, 0.11, False),
        (-0.55, -1.25, 0.22, 0.08, True),  (0.65, -1.35, 0.65, 0.13, True),
        (-1.25, -1.55, 0.18, 0.14, False), (1.28, -1.60, 0.50, 0.14, True),
        (-0.35, -0.60, 0.95, 0.08, True),  (0.42, -0.70, 1.05, 0.09, True),
        (-0.88, -1.10, 1.25, 0.10, True),  (0.92, -1.15, 1.18, 0.11, False),
    ]
    for ri, (rx, ry, rz, rsz, is_glass) in enumerate(rock_seeds):
        if is_glass:
            rk = make_rbox(f'{p}shard_{ri}', (rsz * 1.8, rsz * 0.22, rsz * 1.4), bevel=0.005, loc=(rx, ry, rz), mat=m_glass, parent=root, col=col)
            rk.visible_shadow = False
        else:
            rk = make_sphere(f'{p}rock_{ri}', rsz, segments=6, rings=4, scale=(1.15, 0.92, 0.85), loc=(rx, ry, rz), mat=m_rock, parent=root, col=col)
            rk.data.polygons.foreach_set('use_smooth', [False] * len(rk.data.polygons))
            rk.data.update()
        rocks.append((rk, (rx, ry, rz)))

    return {'root': root, 'mach_grp': mach_grp, 'sonic_grp': sonic_grp, 'wind_grp': wind_grp, 'rocks': rocks}


def create_q_suv_car(name='Q_SUV', col=None, parent=None, loc=(0, 0, 0)):
    """Instantly recognizable cute stylized Q-Version Red Family SUV (0.5s instant visual read for Shot 05!):
    - Chunky glossy crimson-red SUV body + roof rack + dark tinted wraparound windshield & side windows
    - Glowing white headlights + amber turn signals + silver grille + bumper
    - 4 chunky spinning black tires with shiny alloy rims (`wheels` list returned for rapid spin!)
    - Twin exhaust pipes blasting blazing orange/yellow flames (`flames` list returned!)
    """
    p = name + '_'
    m_red = make_mat(f'{p}red', '#DC2626', roughness=0.22, coat=0.60, coat_roughness=0.10)
    m_glass = make_mat(f'{p}glass', '#1E293B', roughness=0.08, metallic=0.35, coat=0.80)
    m_sil = make_mat(f'{p}sil', '#CBD5E1', roughness=0.22, metallic=0.85)
    m_tire = make_mat(f'{p}tire', '#111827', roughness=0.82)
    m_head = make_mat(f'{p}head', '#FFFBEB', roughness=0.10, emission='#FEF9C3', emission_strength=8.5)
    m_turn = make_mat(f'{p}turn', '#F59E0B', roughness=0.15, emission='#F59E0B', emission_strength=5.5)
    m_dark = make_mat(f'{p}dark', '#334155', roughness=0.55)
    m_fl_out = make_mat(f'{p}fl_o', '#FF5500', roughness=0.2, emission='#FF6B00', emission_strength=6.5, alpha=0.90)
    m_fl_in = make_mat(f'{p}fl_i', '#FEF08A', roughness=0.15, emission='#FDE047', emission_strength=9.5, alpha=0.95)

    root = make_empty(f'{p}root', loc=loc, parent=parent, col=col)
    # Oriented facing slightly front-left (`-Y` is front of SUV facing camera so headlights & grille read immediately!)
    # Lower chassis & main body (`width X = 1.05, length Y = 1.56, height Z = 0.44`)
    make_rbox(f'{p}lower', (1.06, 1.54, 0.42), bevel=0.10, loc=(0, 0, 0.34), mat=m_red, parent=root, col=col)
    # Upper cabin greenhouse
    make_rbox(f'{p}cabin', (0.94, 0.98, 0.36), bevel=0.09, loc=(0, 0.10, 0.68), mat=m_red, parent=root, col=col)
    # Wraparound dark tinted front windshield + side windows
    make_rbox(f'{p}windshield', (0.84, 0.14, 0.25), bevel=0.04, loc=(0, -0.35, 0.67), rot=(math.radians(20), 0, 0), mat=m_glass, parent=root, col=col)
    make_rbox(f'{p}sidewin', (0.97, 0.80, 0.22), bevel=0.03, loc=(0, 0.12, 0.68), mat=m_glass, parent=root, col=col)
    # Silver roof rails
    for sx in (-0.34, 0.34):
        make_rbox(f'{p}rack_{sx}', (0.045, 0.78, 0.045), bevel=0.015, loc=(sx, 0.12, 0.88), mat=m_sil, parent=root, col=col)
    # Front bumper, silver grille & bright glowing dual headlights!
    make_rbox(f'{p}bumper_f', (1.10, 0.16, 0.16), bevel=0.05, loc=(0, -0.76, 0.20), mat=m_dark, parent=root, col=col)
    make_rbox(f'{p}grille', (0.46, 0.08, 0.16), bevel=0.025, loc=(0, -0.76, 0.36), mat=m_sil, parent=root, col=col)
    for sx in (-1, 1):
        hl = make_rbox(f'{p}hl_{sx}', (0.20, 0.09, 0.12), bevel=0.035, loc=(sx * 0.36, -0.75, 0.38), mat=m_head, parent=root, col=col)
        hl.visible_shadow = False
        ts = make_rbox(f'{p}ts_{sx}', (0.10, 0.08, 0.07), bevel=0.02, loc=(sx * 0.44, -0.74, 0.27), mat=m_turn, parent=root, col=col)
        ts.visible_shadow = False
        # Side mirrors
        make_rbox(f'{p}mir_{sx}', (0.14, 0.08, 0.09), bevel=0.025, loc=(sx * 0.56, -0.22, 0.58), mat=m_red, parent=root, col=col)

    # 4 Chunky Spinning Black Tires with Alloy Rims & spoke bar (so spin is super visible!)
    wheels = []
    for wx in (-0.54, 0.54):
        for wy in (-0.46, 0.46):
            w_piv = make_empty(f'{p}w_{wx}_{wy}', (wx, wy, 0.18), parent=root, col=col)
            make_cylinder(f'{p}tire_{wx}_{wy}', 0.21, 0.21, 0.15, bevel=0.035, loc=(0, 0, 0), rot=(0, math.pi * 0.5, 0), mat=m_tire, parent=w_piv, col=col)
            make_cylinder(f'{p}rim_{wx}_{wy}', 0.115, 0.115, 0.162, bevel=0.015, loc=(0, 0, 0), rot=(0, math.pi * 0.5, 0), mat=m_sil, parent=w_piv, col=col)
            make_rbox(f'{p}spoke_{wx}_{wy}', (0.17, 0.18, 0.036), bevel=0.008, loc=(0, 0, 0), mat=m_dark, parent=w_piv, col=col)
            wheels.append(w_piv)

    # Twin side-rear turbo exhaust pipes shooting blazing flames outward left & right!
    flames = []
    for side, sx in (('L', -1), ('R', 1)):
        noz = make_empty(f'{p}noz_{side}', (sx * 0.54, 0.62, 0.20), rot=(0, -sx * math.radians(78), 0), parent=root, col=col)
        make_cylinder(f'{p}pipe_{side}', 0.055, 0.048, 0.20, loc=(0, 0, -0.05), mat=m_sil, parent=noz, col=col)
        fl = make_empty(f'{p}fl_{side}', (0, 0, -0.16), parent=noz, col=col)
        make_cylinder(f'{p}fo_{side}', 0.006, 0.11, 0.42, segments=10, loc=(0, 0, -0.20), mat=m_fl_out, parent=fl, col=col).visible_shadow = False
        make_cylinder(f'{p}fi_{side}', 0.004, 0.065, 0.26, segments=10, loc=(0, 0, -0.12), mat=m_fl_in, parent=fl, col=col).visible_shadow = False
        flames.append(fl)

    return {'root': root, 'wheels': wheels, 'flames': flames}


def create_v6_engine(name='V6Engine', col=None, parent=None, loc=(0, 0, 0)):
    """Vibrant low-poly Red & Silver 132HP V6 SUV Engine with dual exhaust headers & blazing flames (shot_05.jpg!)."""
    p = name + '_'
    m_red = make_mat(f'{p}red', '#DC2626', roughness=0.28, coat=0.45, coat_roughness=0.14)
    m_red_dk = make_mat(f'{p}red_dk', '#991B1B', roughness=0.38)
    m_sil = make_mat(f'{p}silver', '#CBD5E1', roughness=0.22, metallic=0.86, coat=0.28)
    m_steel = make_mat(f'{p}steel', '#64748B', roughness=0.30, metallic=0.82)
    m_dark = make_mat(f'{p}dark', '#1E293B', roughness=0.45)
    m_flame_out = make_mat(f'{p}flame_out', '#FF5500', roughness=0.20, emission='#FF6B00', emission_strength=6.5, alpha=0.90)
    m_flame_in = make_mat(f'{p}flame_in', '#FEF08A', roughness=0.15, emission='#FDE047', emission_strength=9.5, alpha=0.95)

    root = make_empty(f'{p}root', loc=loc, parent=parent, col=col)

    # Central lower oil pan & red V-engine crankcase block (bottom rests cleanly near Z = 0.0!)
    make_rbox(f'{p}pan', (0.62, 0.72, 0.16), bevel=0.035, loc=(0, 0, 0.08), mat=m_red_dk, parent=root, col=col)
    make_rbox(f'{p}block', (0.76, 0.78, 0.42), bevel=0.06, loc=(0, 0, 0.34), mat=m_red, parent=root, col=col)

    # Front timing cover & silver pulleys facing camera (-Y)
    make_rbox(f'{p}front_plate', (0.56, 0.08, 0.46), bevel=0.03, loc=(0, -0.40, 0.34), mat=m_sil, parent=root, col=col)
    make_cylinder(f'{p}pulley_big', 0.14, 0.14, 0.07, bevel=0.014, loc=(0, -0.45, 0.28), rot=(math.pi * 0.5, 0, 0), mat=m_steel, parent=root, col=col)
    make_cylinder(f'{p}pulley_hub', 0.065, 0.065, 0.09, bevel=0.01, loc=(0, -0.46, 0.28), rot=(math.pi * 0.5, 0, 0), mat=m_sil, parent=root, col=col)
    make_cylinder(f'{p}pulley_top', 0.078, 0.078, 0.07, bevel=0.012, loc=(0.0, -0.44, 0.52), rot=(math.pi * 0.5, 0, 0), mat=m_dark, parent=root, col=col)

    # Twin angled V6 cylinder banks (Left +X, Right -X tilted ±32 deg!)
    flames = []
    for side, sx in (('L', 1), ('R', -1)):
        bank = make_empty(f'{p}bank_{side}', (sx * 0.26, 0.0, 0.52), rot=(0, sx * math.radians(32.0), 0), parent=root, col=col)
        make_rbox(f'{p}cyl_{side}', (0.34, 0.76, 0.28), bevel=0.045, loc=(0, 0, 0.06), mat=m_red, parent=bank, col=col)
        make_rbox(f'{p}vcov_{side}', (0.32, 0.72, 0.11), bevel=0.032, loc=(0, 0, 0.22), mat=m_sil, parent=bank, col=col)
        # 3 dark ignition coil caps per bank (6 total = V6!)
        for ci, cy in enumerate((-0.22, 0.0, 0.22)):
            make_cylinder(f'{p}coil_{side}_{ci}', 0.042, 0.042, 0.055, bevel=0.008, loc=(0, cy, 0.29), mat=m_dark, parent=bank, col=col)

        # 3 Chrome exhaust header pipes sweeping outward & downward from each bank!
        for pi, py in enumerate((-0.20, 0.0, 0.20)):
            make_cylinder(
                f'{p}pipe_{side}_{pi}', 0.028, 0.028, 0.42, bevel=0.005,
                loc=(sx * 0.46, py * 0.75, 0.28),
                rot=(0, -sx * math.radians(52.0), 0),
                mat=m_sil, parent=root, col=col,
            )
        # Collector exhaust nozzle pointing cleanly OUTWARD & DOWN (`-sx * 58 deg` so local -Z shoots out!)
        noz = make_empty(f'{p}noz_{side}', (sx * 0.62, 0.0, 0.16), rot=(0, -sx * math.radians(58.0), 0), parent=root, col=col)
        make_cylinder(f'{p}coll_{side}', 0.065, 0.052, 0.22, bevel=0.010, loc=(0, 0, -0.06), mat=m_steel, parent=noz, col=col)

        # Multi-layer glowing orange/yellow exhaust flame cone shooting out of collector!
        fl_grp = make_empty(f'{p}flame_{side}', (0, 0, -0.18), parent=noz, col=col)
        f_out = make_cylinder(f'{p}fl_out_{side}', 0.006, 0.125, 0.46, segments=10, loc=(0, 0, -0.22), mat=m_flame_out, parent=fl_grp, col=col)
        f_in = make_cylinder(f'{p}fl_in_{side}', 0.004, 0.072, 0.30, segments=10, loc=(0, 0, -0.14), mat=m_flame_in, parent=fl_grp, col=col)
        f_out.visible_shadow = False
        f_in.visible_shadow = False
        flames.append(fl_grp)

    # Top chunky silver supercharger blower intake scoop (`shot_05.jpg`!)
    make_rbox(f'{p}blower_base', (0.34, 0.56, 0.18), bevel=0.035, loc=(0, 0.02, 0.74), mat=m_sil, parent=root, col=col)
    make_rbox(f'{p}scoop', (0.42, 0.50, 0.16), bevel=0.032, loc=(0, -0.04, 0.88), mat=m_sil, parent=root, col=col)
    make_rbox(f'{p}scoop_in', (0.34, 0.06, 0.10), bevel=0.012, loc=(0, -0.28, 0.88), mat=m_red, parent=root, col=col)

    return {'root': root, 'flames': flames}


def create_floor_cracks(name='FloorCracks', col=None):
    """7 jagged branching radial concrete cracks exploding outward from under Xiaojiu's feet (shot_05.jpg!)."""
    p = name + '_'
    m_crack = make_mat(f'{p}dark', '#111827', roughness=0.92)
    root = make_empty(f'{p}root', (0, 0, 0.008), col=col)

    angles_deg = (-158, -118, -72, -32, 18, 65, 132)
    for ci, adeg in enumerate(angles_deg):
        rad = math.radians(adeg)
        # Main crack ray (2 jagged segments)
        len1 = 0.65 + (ci % 3) * 0.18
        len2 = 0.52 + ((ci + 1) % 3) * 0.16
        x1, y1 = math.cos(rad) * (len1 * 0.5 + 0.12), math.sin(rad) * (len1 * 0.5 + 0.12)
        make_rbox(f'{p}c1_{ci}', (len1, 0.042, 0.010), bevel=0.002, loc=(x1, y1, 0.0), rot=(0, 0, rad), mat=m_crack, parent=root, col=col)
        rad2 = rad + (0.28 if ci % 2 == 0 else -0.28)
        jx, jy = math.cos(rad) * (len1 + 0.10), math.sin(rad) * (len1 + 0.10)
        x2, y2 = jx + math.cos(rad2) * (len2 * 0.5), jy + math.sin(rad2) * (len2 * 0.5)
        make_rbox(f'{p}c2_{ci}', (len2, 0.026, 0.009), bevel=0.002, loc=(x2, y2, 0.0), rot=(0, 0, rad2), mat=m_crack, parent=root, col=col)
        # Side hairline fork
        rad3 = rad - (0.48 if ci % 2 == 0 else -0.48)
        x3, y3 = jx + math.cos(rad3) * 0.22, jy + math.sin(rad3) * 0.22
        make_rbox(f'{p}c3_{ci}', (0.42, 0.018, 0.008), bevel=0.001, loc=(x3, y3, 0.0), rot=(0, 0, rad3), mat=m_crack, parent=root, col=col)

    return {'root': root}


def create_battery_pack(name='PhoneBattery', col=None, parent=None, loc=(0, 0, 0)):
    """Chunky stylized 5000mAh smartphone lithium battery pack with 4 animated glowing charge bars & overheat red glow!"""
    p = name + '_'
    m_case = make_mat(f'{p}case', '#1E293B', roughness=0.32, metallic=0.45, coat=0.25)
    m_trim = make_mat(f'{p}trim', '#64748B', roughness=0.26, metallic=0.80)
    m_bar_g = make_mat(f'{p}bar_g', '#22C55E', roughness=0.20, emission='#22C55E', emission_strength=4.2)
    m_bar_y = make_mat(f'{p}bar_y', '#FACC15', roughness=0.20, emission='#FACC15', emission_strength=4.5)
    m_bar_r = make_mat(f'{p}bar_r', '#EF4444', roughness=0.18, emission='#FF2A3B', emission_strength=6.5)

    # Animatable overheat red glow material on main battery pouch!
    m_hot = bpy.data.materials.new(f'{p}hot_body')
    nt = m_hot.node_tree
    nodes, links = nt.nodes, nt.links
    bsdf = nodes.get('Principled BSDF')
    hot_val = nodes.new('ShaderNodeValue')
    hot_val.name = 'HotMix'
    hot_val.outputs[0].default_value = 0.0
    mc = nodes.new('ShaderNodeMix')
    mc.data_type = 'RGBA'
    mc.inputs['A'].default_value = hex_to_rgba('#1E293B', 1.0)
    mc.inputs['B'].default_value = hex_to_rgba('#FF3B1F', 1.0)
    links.new(hot_val.outputs[0], mc.inputs['Factor'])
    links.new(mc.outputs['Result'], bsdf.inputs['Base Color'])
    bsdf.inputs['Emission Color'].default_value = hex_to_rgba('#FF4500', 1.0)
    mul = nodes.new('ShaderNodeMath')
    mul.operation = 'MULTIPLY'
    mul.inputs[1].default_value = 7.5
    links.new(hot_val.outputs[0], mul.inputs[0])
    links.new(mul.outputs['Value'], bsdf.inputs['Emission Strength'])
    bsdf.inputs['Roughness'].default_value = 0.28

    root = make_empty(f'{p}root', loc=loc, parent=parent, col=col)
    make_rbox(f'{p}body', (0.28, 0.14, 0.17), bevel=0.025, loc=(0, 0, 0), mat=m_hot, parent=root, col=col)
    make_rbox(f'{p}cap_l', (0.04, 0.148, 0.178), bevel=0.010, loc=(-0.13, 0, 0), mat=m_trim, parent=root, col=col)
    make_rbox(f'{p}cap_r', (0.04, 0.148, 0.178), bevel=0.010, loc=( 0.13, 0, 0), mat=m_trim, parent=root, col=col)
    # 4 front charge LED segments (right to left drain!)
    bars = []
    bar_mats = [m_bar_r, m_bar_y, m_bar_g, m_bar_g]
    for bi, bx in enumerate((-0.072, -0.024, 0.024, 0.072)):
        b = make_rbox(f'{p}bar_{bi}', (0.036, 0.022, 0.095), bevel=0.006, loc=(bx, -0.072, 0), mat=bar_mats[bi], parent=root, col=col)
        bars.append(b)
    return {'root': root, 'bars': bars, 'hot_val': hot_val}


def create_toy_explosion_fx(name='ToyBoomFX', col=None):
    """Exact shot_06.jpg designer-toy explosion:
    - Glowing white-orange overlapping sphere cluster fireball
    - Curling diagonal plume of chunky matte charcoal smoke spheres rising into twilight sky
    - 18 elongated glowing golden spark needles streaking diagonally across foreground!
    """
    p = name + '_'
    m_core = make_mat(f'{p}core', '#FFFBEB', roughness=0.2, emission='#FFF7D6', emission_strength=7.5)
    m_fire = make_mat(f'{p}fire', '#FF8C24', roughness=0.3, emission='#FF6B1A', emission_strength=4.2)
    m_smoke = make_mat(f'{p}smoke', '#475569', roughness=0.88)
    m_smoke_dk = make_mat(f'{p}smoke_dk', '#334155', roughness=0.92)
    m_spark = make_mat(f'{p}spark', '#FEF08A', roughness=0.15, emission='#FDE047', emission_strength=9.5)

    root = make_empty(f'{p}root', (0, 0, 0), col=col)

    # 1. Fireball cluster (12 overlapping plump balls right on top-right of helmet!)
    fire_grp = make_empty(f'{p}fire_grp', (0.12, 0.0, 1.82), parent=root, col=col)
    fire_specs = [
        ( 0.00,  0.00,  0.00, 0.24, True),
        ( 0.16, -0.04,  0.10, 0.22, True),
        (-0.14,  0.03,  0.08, 0.19, True),
        ( 0.06, -0.06,  0.22, 0.20, True),
        ( 0.28,  0.02, -0.02, 0.18, False),
        ( 0.22, -0.05,  0.24, 0.19, False),
        (-0.08, -0.05,  0.20, 0.17, False),
        ( 0.10,  0.06, -0.14, 0.16, False),
        ( 0.34, -0.03,  0.14, 0.16, False),
        (-0.20,  0.02, -0.04, 0.15, False),
    ]
    for fi, (fx, fy, fz, fr, is_core) in enumerate(fire_specs):
        sp = make_sphere(f'{p}fb_{fi}', fr, segments=16, rings=12, loc=(fx, fy, fz), mat=m_core if is_core else m_fire, parent=fire_grp, col=col)
        sp.visible_shadow = False

    # 2. Rising fluffy diagonal low-poly smoke cloud (20 varied plump dark-grey spheres curling up-right like shot_06.jpg!)
    smoke_balls = []
    for si in range(20):
        u = si / 19.0
        jitter_x = 0.16 * math.sin(si * 2.7)
        jitter_y = 0.14 * math.cos(si * 3.1)
        sx = 0.22 + u * 0.78 + jitter_x
        sy = 0.08 + jitter_y
        sz = 2.02 + u * 2.15
        sr = 0.13 + 0.11 * math.sin(u * math.pi * 0.90) + (0.045 if si % 3 == 0 else -0.02)
        sb = make_sphere(f'{p}sm_{si}', max(0.08, sr), segments=14, rings=10, loc=(sx, sy, sz), mat=m_smoke if si % 2 == 0 else m_smoke_dk, parent=root, col=col)
        smoke_balls.append((sb, (sx, sy, sz), sr, u))

    # 3. 18 Elongated glowing golden spark streaks shooting out across foreground & rooftop corner!
    sparks = []
    spark_dirs = [
        (-1.0, -0.5, -0.6), (-0.8, -0.6, -0.9), (-1.1, -0.3, -0.3),
        (-0.6, -0.8, -0.8), (-0.9, -0.7, -0.4), (-0.4, -0.9, -1.0),
        ( 0.9, -0.5, -0.6), ( 1.1, -0.4, -0.3), ( 0.7, -0.7, -0.9),
        ( 0.5, -0.8,  0.4), (-0.7, -0.4,  0.6), ( 0.8, -0.3,  0.7),
        (-1.2, -0.8, -0.7), ( 1.2, -0.7, -0.5), (-0.3, -1.0, -0.6),
        ( 0.3, -1.0, -0.8), (-0.8, -0.9,  0.2), ( 0.9, -0.8,  0.3),
    ]
    for ki, (dx, dy, dz) in enumerate(spark_dirs):
        ln = math.sqrt(dx * dx + dy * dy + dz * dz) + 1e-6
        ux, uy, uz = dx / ln, dy / ln, dz / ln
        # Orient thin streak cylinder along direction vector
        yaw = -math.atan2(ux, uy)
        pitch = math.atan2(uz, math.hypot(ux, uy))
        spk = make_cylinder(
            f'{p}spk_{ki}', 0.008, 0.004, 0.32, segments=6,
            loc=(0.12, 0.0, 1.82),
            rot=(math.pi * 0.5 - pitch, 0.0, yaw),
            mat=m_spark, parent=root, col=col,
        )
        spk.visible_shadow = False
        sparks.append((spk, (ux, uy, uz)))

    return {'root': root, 'fire_grp': fire_grp, 'smoke_balls': smoke_balls, 'sparks': sparks}


def setup_golden_sunset_world(scene, zenith='#D99B6C', mid='#F7C68E', horizon='#FCE2BA', strength=1.15):
    """Warm golden-hour sunset sky gradient matching shot_07.jpg, shot_08.jpg & shot_09.jpg!"""
    if not scene.world:
        scene.world = bpy.data.worlds.new('GoldenSunsetWorld')
    w = scene.world
    nt = w.node_tree
    nodes, links = nt.nodes, nt.links
    nodes.clear()
    out = nodes.new('ShaderNodeOutputWorld')
    bg = nodes.new('ShaderNodeBackground')
    bg.inputs['Strength'].default_value = strength

    tc = nodes.new('ShaderNodeTexCoord')
    sep = nodes.new('ShaderNodeSeparateXYZ')
    ramp = nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.interpolation = 'B_SPLINE'
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = hex_to_rgba(horizon, 1.0)
    ramp.color_ramp.elements[1].position = 0.52
    ramp.color_ramp.elements[1].color = hex_to_rgba(zenith, 1.0)
    em = ramp.color_ramp.elements.new(0.18)
    em.color = hex_to_rgba(mid, 1.0)

    links.new(tc.outputs['Generated'], sep.inputs['Vector'])
    links.new(sep.outputs['Z'], ramp.inputs['Fac'])
    links.new(ramp.outputs['Color'], bg.inputs['Color'])
    links.new(bg.outputs['Background'], out.inputs['Surface'])


def setup_magic_hour_world(scene, zenith='#1B2754', mid='#8B6499', horizon='#F7BFA2', strength=1.12):
    """Cinematic Blue-Lavender-Peach Magic Hour sky gradient for Shot 09 Titanium Head portrait!"""
    if not scene.world:
        scene.world = bpy.data.worlds.new('MagicHourWorld')
    w = scene.world
    w.use_nodes = True
    nt = w.node_tree
    nodes, links = nt.nodes, nt.links
    nodes.clear()
    out = nodes.new('ShaderNodeOutputWorld')
    bg = nodes.new('ShaderNodeBackground')
    bg.inputs['Strength'].default_value = strength

    tc = nodes.new('ShaderNodeTexCoord')
    sep = nodes.new('ShaderNodeSeparateXYZ')
    ramp = nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.interpolation = 'B_SPLINE'
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = hex_to_rgba(horizon, 1.0)
    ramp.color_ramp.elements[1].position = 0.50
    ramp.color_ramp.elements[1].color = hex_to_rgba(zenith, 1.0)
    em = ramp.color_ramp.elements.new(0.18)
    em.color = hex_to_rgba(mid, 1.0)

    links.new(tc.outputs['Generated'], sep.inputs['Vector'])
    links.new(sep.outputs['Z'], ramp.inputs['Fac'])
    links.new(ramp.outputs['Color'], bg.inputs['Color'])
    links.new(bg.outputs['Background'], out.inputs['Surface'])


def create_legal_copter_rig(xj, name='LegalCopter', col=None, tip_hex='#F97316', accent_hex='#38BDF8'):
    """Physically-legal Bamboo Copter gear matching shot_07.jpg & shot_08.jpg:
    - Translucent glowing cyan aviator goggles across Xiaojiu's eyes
    - 40 kg twin-cylinder metallic turboshaft backpack with turbine intakes, accent stripes & nozzles
    - Massive 4-meter wide counter-rotating coaxial carbon-charcoal + safety-orange-tip helicopter rotors!
    """
    p = name + '_'
    m_steel = make_mat(f'{p}steel', '#CBD5E1', roughness=0.22, metallic=0.88, coat=0.28)
    m_steel_dk = make_mat(f'{p}steel_dk', '#334155', roughness=0.34, metallic=0.82)
    m_accent = make_mat(f'{p}accent', accent_hex, roughness=0.26, coat=0.40)
    m_blade = make_mat(f'{p}blade', '#1F2937', roughness=0.30, coat=0.28)
    m_tip = make_mat(f'{p}tip', tip_hex, roughness=0.24, coat=0.35, emission=tip_hex, emission_strength=0.30)
    m_stripe = make_mat(f'{p}stripe', '#F8FAFC', roughness=0.26, coat=0.30)
    m_gog_lens = make_mat(f'{p}gog_lens', '#67E8F9', roughness=0.08, coat=0.85, emission='#22D3EE', emission_strength=0.40, alpha=0.46)
    m_gog_rim = make_mat(f'{p}gog_rim', '#0284C7', roughness=0.22, coat=0.45)
    m_strap = make_mat(f'{p}strap', '#334155', roughness=0.65)
    m_blur = make_mat(f'{p}blur', '#334155', roughness=0.40, alpha=0.14)

    # 1. Translucent Cyan Aviation Goggles parented to head_squash
    hz = 0.235
    goggles = make_empty(f'{p}goggles', (0, -0.270, hz - 0.012), parent=xj['head_squash'], col=col)
    glens = make_rbox(f'{p}glens', (0.44, 0.036, 0.145), bevel=0.032, loc=(0, 0, 0), mat=m_gog_lens, parent=goggles, col=col)
    glens.visible_shadow = False
    make_rbox(f'{p}grim_t', (0.46, 0.044, 0.022), bevel=0.008, loc=(0, 0.004,  0.072), mat=m_gog_rim, parent=goggles, col=col)
    make_rbox(f'{p}grim_b', (0.46, 0.044, 0.022), bevel=0.008, loc=(0, 0.004, -0.072), mat=m_gog_rim, parent=goggles, col=col)
    for sx in (-1, 1):
        make_rbox(f'{p}grim_s_{sx}', (0.032, 0.056, 0.155), bevel=0.010, loc=(sx * 0.225, 0.014, 0), mat=m_gog_rim, parent=goggles, col=col)
        make_rbox(f'{p}gstrap_{sx}', (0.022, 0.42, 0.055), bevel=0.008, loc=(sx * 0.275, 0.22, 0), mat=m_strap, parent=goggles, col=col)

    # 2. 40 kg Twin-Cylinder Metallic Turboshaft Backpack parented to torso!
    pack = make_empty(f'{p}backpack', (0, 0.28, 0.26), parent=xj['torso'], col=col)
    make_rbox(f'{p}pack_frame', (0.42, 0.18, 0.40), bevel=0.045, loc=(0, 0.0, 0.0), mat=m_steel_dk, parent=pack, col=col)
    for side, sx in (('L', 1), ('R', -1)):
        make_cylinder(f'{p}cyl_{side}', 0.125, 0.125, 0.46, bevel=0.022, loc=(sx * 0.165, 0.08, 0.02), mat=m_steel, parent=pack, col=col)
        make_sphere(f'{p}cap_{side}', 0.124, scale=(1.0, 1.0, 0.72), loc=(sx * 0.165, 0.08, 0.25), mat=m_steel, parent=pack, col=col)
        make_cylinder(f'{p}ring_{side}', 0.133, 0.133, 0.052, bevel=0.008, loc=(sx * 0.165, 0.08, 0.12), mat=m_accent, parent=pack, col=col)
        make_cylinder(f'{p}ring2_{side}', 0.131, 0.131, 0.036, bevel=0.008, loc=(sx * 0.165, 0.08, -0.10), mat=m_steel_dk, parent=pack, col=col)
        make_cylinder(f'{p}noz_{side}', 0.072, 0.098, 0.12, bevel=0.010, loc=(sx * 0.165, 0.08, -0.24), mat=m_steel_dk, parent=pack, col=col)
        make_rbox(f'{p}hstrap_{side}', (0.055, 0.42, 0.042), bevel=0.012, loc=(sx * 0.16, -0.22, 0.21), mat=m_strap, parent=pack, col=col)

    make_cylinder(f'{p}mast', 0.036, 0.032, 1.32, bevel=0.006, loc=(0, 0.02, 0.82), mat=m_steel, parent=pack, col=col)
    make_cylinder(f'{p}mast_col', 0.058, 0.058, 0.08, bevel=0.012, loc=(0, 0.02, 0.24), mat=m_steel_dk, parent=pack, col=col)

    # 3. Massive 4-Meter Wide Coaxial Carbon + Orange-White-Tip Rotors!
    rotors = []
    blurs = []
    for ri, rz in enumerate((1.12, 1.46)):
        rot = make_empty(f'{p}rotor_{ri}', (0, 0.02, rz), parent=pack, col=col)
        make_cylinder(f'{p}hub_{ri}', 0.085, 0.085, 0.065, bevel=0.012, loc=(0, 0, 0), mat=m_steel_dk, parent=rot, col=col)
        for bi, sx in enumerate((1, -1)):
            make_rbox(
                f'{p}blade_{ri}_{bi}', (1.22, 0.135, 0.026), bevel=0.008,
                loc=(sx * 0.67, 0, 0), rot=(sx * (0.14 if ri == 0 else -0.14), 0, 0),
                mat=m_blade, parent=rot, col=col,
            )
            make_rbox(
                f'{p}wstr_{ri}_{bi}', (0.11, 0.136, 0.027), bevel=0.008,
                loc=(sx * 1.32, 0, 0), rot=(sx * (0.14 if ri == 0 else -0.14), 0, 0),
                mat=m_stripe, parent=rot, col=col,
            )
            make_rbox(
                f'{p}tip_{ri}_{bi}', (0.20, 0.137, 0.028), bevel=0.008,
                loc=(sx * 1.47, 0, 0), rot=(sx * (0.14 if ri == 0 else -0.14), 0, 0),
                mat=m_tip, parent=rot, col=col,
            )
        bd = make_cylinder(f'{p}blur_{ri}', 1.56, 1.56, 0.010, segments=40, loc=(0, 0, 0), mat=m_blur, parent=rot, col=col)
        bd.visible_shadow = False
        rotors.append(rot)
        blurs.append(bd)

    return {'goggles': goggles, 'pack': pack, 'rotors': rotors, 'blurs': blurs}


def apply_titanium_head_mat(xj, name='TitaniumHead'):
    """Swap Xiaojiu's head, ears & nose to gleaming brushed mirror-silver Titanium (`shot_09.jpg`!)!"""
    m_ti = make_mat(f'{name}_mat', '#DCE4EE', roughness=0.16, metallic=0.96, coat=0.55, coat_roughness=0.10)
    for obj in xj['head_squash'].children:
        if any(k in obj.name for k in ('head_mesh', 'ear_', 'nose')):
            if obj.type == 'MESH':
                obj.data.materials.clear()
                obj.data.materials.append(m_ti)
    return m_ti
