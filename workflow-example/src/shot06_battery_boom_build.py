#!/usr/bin/env python3
"""Build EP07 Shot 06 (V2 Redesign) — 5000mAh 0.71s Instant Dead Battery + Rooftop Plug-In -> Zoom-Out Radial City Blackout!
(`shot06_battery_boom.blend`, 186f = 6.20s @ 30fps).

Zero explosion! Pure physical power-drain visual comedy:
- Beat 6A (`f   1..64`, 0.00-2.13s): 50mm close-up in crisp twilight blue-violet night. Xiaojiu snaps chunky `5000mAh`
  green full-charge battery onto top Bamboo Copter (`f 1..10`) -> rotor revs -> all 4 LED charge bars plummet
  `100% -> 0%` in exact 21 frames (`0.71s`, `f 12..33`) -> battery dies flat with blinking sad red empty LED,
  rotor limply sputters & stops tilted, Xiaojiu drops his arms in stunned disbelief!
- Beat 6B (`f  65..92`, 2.17-3.07s): 32mm medium-wide reveals a chunky Rooftop Breaker Box right beside Xiaojiu.
  Determined, Xiaojiu grabs the thick cable plug connected to his Bamboo Copter and SLAMS it straight into the
  breaker box (`f 82`) -> bright cyan electric ZAP sparks!
- Beat 6C (`f  93..186`, 3.10-6.20s): Dramatic aerial Zoom-Out & Climb revealing a sprawling glowing night metropolis!
  An electric cyan power-drain shockwave ring ripples outward from Xiaojiu's rooftop across 5 concentric city rings
  (`Ring 0` own building -> `Ring 1` block & neon -> `Ring 2` downtown -> `Ring 3` outer skyline & TV tower ->
  `Ring 4` distant horizon & bridge), snapping every single building, streetlight & neon sign pitch-black ring by ring
  until only ONE tiny glowing yellow dot remains on Xiaojiu's rooftop!
"""
import math
import sys
from pathlib import Path
import bpy
from mathutils import Euler

SRC_DIR = Path(__file__).resolve().parent
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from b_utils import (
    clear_scene,
    ensure_collection,
    configure_eevee_studio,
    hex_to_rgba,
    make_mat,
    make_empty,
    make_rbox,
    make_sphere,
    make_cylinder,
    make_torus_arc,
    add_light,
    key_transform,
)
from rig_xiaojiu_v4 import create_xiaojiu_v4, set_face_v4, apply_body_pose_v4
from ep07_props import (
    vis_tree,
    create_iron_helmet,
    create_battery_pack,
)

ROOT = SRC_DIR.parent
BLEND_DIR = ROOT / 'blend'
QA_DIR = ROOT / 'frames' / 'shot06_qa'
BLEND_DIR.mkdir(parents=True, exist_ok=True)
QA_DIR.mkdir(parents=True, exist_ok=True)

F_END = 186


def clamp(v, lo=0.0, hi=1.0):
    return max(lo, min(hi, v))


def smoothstep(e0, e1, x):
    t = clamp((x - e0) / max(1e-6, e1 - e0))
    return t * t * (3.0 - 2.0 * t)


def ease_out_cubic(e0, e1, x):
    t = clamp((x - e0) / max(1e-6, e1 - e0))
    return 1.0 - (1.0 - t) ** 3


def ease_in_out_quint(e0, e1, x):
    t = clamp((x - e0) / max(1e-6, e1 - e0))
    if t < 0.5:
        return 16.0 * (t ** 5)
    return 1.0 - ((-2.0 * t + 2.0) ** 5) / 2.0


def lerp(a, b, t):
    return a + (b - a) * t


def aim_cam(cam, loc, target, roll_deg=0.0, lens=24.0, frame=1):
    dx = target[0] - loc[0]
    dy = target[1] - loc[1]
    dz = target[2] - loc[2]
    horiz = math.hypot(dx, dy) + 1e-8
    yaw = -math.atan2(dx, dy)
    pitch = math.atan2(dz, horiz)
    cam.location = loc
    cam.rotation_euler = Euler((math.pi * 0.5 + pitch, math.radians(roll_deg), yaw), 'XYZ')
    cam.keyframe_insert(data_path='location', frame=frame)
    cam.keyframe_insert(data_path='rotation_euler', frame=frame)
    cam.data.lens = lens
    cam.data.keyframe_insert(data_path='lens', frame=frame)


def setup_night_city_world(scene):
    """Deep starry indigo-violet night sky with subtle distant horizon glow so lit city windows POP!"""
    if not scene.world:
        scene.world = bpy.data.worlds.new('NightCityWorld')
    w = scene.world
    w.use_nodes = True
    nt = w.node_tree
    nodes, links = nt.nodes, nt.links
    nodes.clear()
    out = nodes.new('ShaderNodeOutputWorld')
    bg = nodes.new('ShaderNodeBackground')
    bg.inputs['Strength'].default_value = 0.55

    tc = nodes.new('ShaderNodeTexCoord')
    sep = nodes.new('ShaderNodeSeparateXYZ')
    ramp = nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.interpolation = 'B_SPLINE'
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = hex_to_rgba('#232747', 1.0)
    ramp.color_ramp.elements[1].position = 0.45
    ramp.color_ramp.elements[1].color = hex_to_rgba('#091224', 1.0)
    em = ramp.color_ramp.elements.new(0.10)
    em.color = hex_to_rgba('#141E3B', 1.0)

    links.new(tc.outputs['Generated'], sep.inputs['Vector'])
    links.new(sep.outputs['Z'], ramp.inputs['Fac'])
    links.new(ramp.outputs['Color'], bg.inputs['Color'])
    links.new(bg.outputs['Background'], out.inputs['Surface'])


def make_switchable_light_mat(name, lit_hex, off_hex='#111827', strength=5.0):
    """Emissive window / neon / streetlight material driven by one animatable Value node (1.0=ON, 0.0=BLACKOUT)."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nodes, links = nt.nodes, nt.links
    bsdf = nodes.get('Principled BSDF')

    v = nodes.new('ShaderNodeValue')
    v.name = 'PowerOn'
    v.outputs[0].default_value = 1.0

    mc = nodes.new('ShaderNodeMix')
    mc.data_type = 'RGBA'
    mc.inputs['A'].default_value = hex_to_rgba(off_hex, 1.0)
    mc.inputs['B'].default_value = hex_to_rgba(lit_hex, 1.0)
    links.new(v.outputs[0], mc.inputs['Factor'])
    links.new(mc.outputs['Result'], bsdf.inputs['Base Color'])

    bsdf.inputs['Emission Color'].default_value = hex_to_rgba(lit_hex, 1.0)
    mul = nodes.new('ShaderNodeMath')
    mul.operation = 'MULTIPLY'
    mul.inputs[1].default_value = strength
    links.new(v.outputs[0], mul.inputs[0])
    links.new(mul.outputs['Value'], bsdf.inputs['Emission Strength'])
    bsdf.inputs['Roughness'].default_value = 0.25
    return m, v


def build_night_metropolis(col):
    """Build Xiaojiu's hero rooftop + 5 concentric radial city rings (`ring 0..4`) that snap pitch-black in a wave!"""
    m_deck = make_mat('N_Deck', '#475569', roughness=0.78)
    m_para = make_mat('N_Para', '#334155', roughness=0.70)
    m_cap = make_mat('N_Cap', '#64748B', roughness=0.58)
    m_bldg_a = make_mat('N_BldgA', '#1E293B', roughness=0.72)
    m_bldg_b = make_mat('N_BldgB', '#172033', roughness=0.74)
    m_bldg_c = make_mat('N_BldgC', '#243047', roughness=0.68)
    m_ground = make_mat('N_Ground', '#0B1120', roughness=0.92)
    m_road = make_mat('N_Road', '#162032', roughness=0.85)
    m_metal = make_mat('N_Metal', '#94A3B8', roughness=0.30, metallic=0.82)

    # 5 radial power-ring controllers: each ring has warm windows, cool windows, and vivid neon/streetlights!
    ring_vals = []
    ring_mats = []
    for ri in range(5):
        mw, vw = make_switchable_light_mat(f'Ring{ri}_WinWarm', '#FFE08A', '#0E1525', strength=5.2)
        mc, vc = make_switchable_light_mat(f'Ring{ri}_WinCool', '#BAE6FD', '#0E1525', strength=4.6)
        mn, vn = make_switchable_light_mat(f'Ring{ri}_Neon', '#FF4D9D' if ri % 2 == 1 else '#38BDF8', '#141B2D', strength=7.5)
        ms, vs = make_switchable_light_mat(f'Ring{ri}_Street', '#FDE047', '#0F172A', strength=6.2)
        ring_vals.append([vw, vc, vn, vs])
        ring_mats.append((mw, mc, mn, ms))

    # Ground plane & avenue grid far below (`Z = -22.0`)
    make_rbox('CityGround', (260.0, 260.0, 1.0), bevel=0.0, loc=(0, 12, -22.5), mat=m_ground, col=col)
    for rx in (-32, -16, 0, 16, 32):
        make_rbox(f'RoadX_{rx}', (3.2, 220.0, 0.1), bevel=0.0, loc=(rx, 15, -21.95), mat=m_road, col=col)
    for ry in (-16, 0, 16, 32, 48, 64):
        make_rbox(f'RoadY_{ry}', (220.0, 3.2, 0.1), bevel=0.0, loc=(0, ry, -21.95), mat=m_road, col=col)

    # ======================== RING 0: HERO ROOFTOP & OWN BUILDING (`r = 0`) ========================
    hero_b = make_empty('HeroBuilding', (0, 0, 0), col=col)
    # Main tower shaft directly beneath deck (`Z = -22..0`)
    make_rbox('HeroShaft', (8.2, 8.2, 22.0), bevel=0.14, loc=(0, 0, -11.0), mat=m_bldg_a, parent=hero_b, col=col)
    # Rooftop deck (strictly top at Z=0.0) & low parapet
    make_rbox('HeroDeck', (8.4, 8.4, 0.50), bevel=0.06, loc=(0, 0, -0.25), mat=m_deck, parent=hero_b, col=col)
    for side, loc, sz in (
        ('back',  (0,  4.0, 0.34), (8.4, 0.36, 0.68)),
        ('front', (0, -4.0, 0.34), (8.4, 0.36, 0.68)),
        ('left',  (-4.0, 0, 0.34), (0.36, 7.8, 0.68)),
        ('right', ( 4.0, 0, 0.34), (0.36, 7.8, 0.68)),
    ):
        make_rbox(f'HeroPara_{side}', sz, bevel=0.04, loc=loc, mat=m_para, parent=hero_b, col=col)
        make_rbox(f'HeroCap_{side}', (sz[0] + 0.05, sz[1] + 0.05, 0.07), bevel=0.02, loc=(loc[0], loc[1], 0.70), mat=m_cap, parent=hero_b, col=col)
    # Back stair-access hut & rooftop edge floodlight bar (Ring 0!)
    make_rbox('HeroHut', (1.9, 1.7, 2.0), bevel=0.08, loc=(2.6, 2.5, 1.0), mat=m_para, parent=hero_b, col=col)
    make_rbox('HeroRoofLight', (1.6, 0.14, 0.14), bevel=0.03, loc=(2.6, 1.62, 1.72), mat=ring_mats[0][0], parent=hero_b, col=col)
    # Glowing windows on our own building's front (-Y) and side faces (Ring 0!)
    for fi in range(6):
        wz = -2.2 - fi * 3.0
        mw0 = ring_mats[0][0] if fi % 2 == 0 else ring_mats[0][1]
        make_rbox(f'HeroWinF_{fi}', (6.6, 0.16, 1.15), bevel=0.03, loc=(0, -4.12, wz), mat=mw0, parent=hero_b, col=col)
        make_rbox(f'HeroWinL_{fi}', (0.16, 6.6, 1.15), bevel=0.03, loc=(-4.12, 0, wz), mat=mw0, parent=hero_b, col=col)
        make_rbox(f'HeroWinR_{fi}', (0.16, 6.6, 1.15), bevel=0.03, loc=( 4.12, 0, wz), mat=mw0, parent=hero_b, col=col)

    # ======================== RINGS 1..4: EXPANSIVE LIT METROPOLIS ========================
    bldg_mats = (m_bldg_a, m_bldg_b, m_bldg_c)

    def add_city_tower(name, x, y, wx, wy, wz, ring_idx, neon=False, spire=False):
        mw, mc, mn, ms = ring_mats[ring_idx]
        mb = bldg_mats[(abs(int(x * 3 + y * 5)) + ring_idx) % 3]
        base_z = -22.0
        make_rbox(f'{name}_body', (wx, wy, wz), bevel=0.18, loc=(x, y, base_z + wz * 0.5), mat=mb, col=col)
        # Glowing window bands on front (-Y) and both visible flanks
        n_rows = max(3, min(8, int(wz // 3.4)))
        for ri_row in range(n_rows):
            rz = base_z + 2.4 + ri_row * ((wz - 3.6) / max(1, n_rows - 1))
            w_mat = mw if ((ri_row + int(abs(x))) % 3 != 0) else mc
            make_rbox(f'{name}_wf_{ri_row}', (wx * 0.78, 0.22, 1.15), bevel=0.03, loc=(x, y - wy * 0.5 - 0.04, rz), mat=w_mat, col=col)
            if x > 2.0:
                make_rbox(f'{name}_wl_{ri_row}', (0.22, wy * 0.74, 1.15), bevel=0.03, loc=(x - wx * 0.5 - 0.04, y, rz), mat=w_mat, col=col)
            elif x < -2.0:
                make_rbox(f'{name}_wr_{ri_row}', (0.22, wy * 0.74, 1.15), bevel=0.03, loc=(x + wx * 0.5 + 0.04, y, rz), mat=w_mat, col=col)
        # Glowing rooftop neon signboard or crown strip
        if neon:
            make_rbox(f'{name}_neon', (wx * 0.68, 0.35, 1.35), bevel=0.06, loc=(x, y - wy * 0.32, base_z + wz + 0.85), mat=mn, col=col)
        if spire:
            make_cylinder(f'{name}_spire', 0.22, 0.08, 7.5, loc=(x, y, base_z + wz + 3.7), mat=m_metal, col=col)
            make_sphere(f'{name}_beacon', 0.45, loc=(x, y, base_z + wz + 7.6), mat=mn, col=col)

    # Ring 1 (`r ~ 11..20m`, surrounding hero block)
    ring1_specs = [
        (-11.5,   2.0, 6.2, 6.2, 23.0, True,  False),
        ( 11.8,   1.5, 6.5, 6.2, 24.5, True,  False),
        ( -9.5,  12.5, 6.4, 6.4, 26.5, False, False),
        (  9.8,  13.0, 6.8, 6.2, 25.0, True,  False),
        (  0.0,  14.5, 7.4, 6.0, 27.5, True,  False),
        (-13.0, -10.5, 6.0, 6.0, 20.5, False, False),
        ( 13.5, -10.0, 6.2, 6.0, 21.0, False, False),
        (-17.5,  10.0, 5.8, 5.8, 22.0, True,  False),
        ( 18.0,   9.5, 6.0, 6.0, 23.5, False, False),
    ]
    for i, sp in enumerate(ring1_specs):
        add_city_tower(f'R1_{i}', sp[0], sp[1], sp[2], sp[3], sp[4], 1, neon=sp[5], spire=sp[6])

    # Ring 2 (`r ~ 22..38m`, mid-city downtown)
    ring2_specs = [
        (-22.5,  19.0, 7.2, 7.2, 31.0, True,  False),
        (-11.0,  25.5, 7.6, 7.0, 34.0, True,  True),
        (  1.5,  27.0, 8.2, 7.2, 36.0, True,  False),
        ( 13.5,  25.0, 7.4, 7.2, 33.5, False, True),
        ( 23.5,  19.5, 7.2, 7.0, 30.0, True,  False),
        (-25.5,   4.0, 6.8, 6.8, 26.5, False, False),
        ( 26.0,   3.5, 7.0, 6.8, 28.0, True,  False),
        (-24.0, -11.0, 6.5, 6.5, 22.0, False, False),
        ( 24.5, -10.5, 6.5, 6.5, 22.5, False, False),
        (-30.0,  15.0, 7.0, 7.0, 28.0, True,  False),
        ( 31.0,  14.5, 7.2, 7.0, 29.0, False, False),
    ]
    for i, sp in enumerate(ring2_specs):
        add_city_tower(f'R2_{i}', sp[0], sp[1], sp[2], sp[3], sp[4], 2, neon=sp[5], spire=sp[6])

    # Ring 3 (`r ~ 40..62m`, outer skyscrapers + Iconic City TV Tower!)
    ring3_specs = [
        (-36.0,  32.0, 8.2, 8.0, 39.0, True,  False),
        (-22.0,  40.0, 8.6, 8.2, 42.0, True,  True),
        ( -7.5,  44.0, 9.2, 8.4, 46.0, True,  True),
        (  8.5,  43.0, 8.8, 8.2, 43.0, False, False),
        ( 23.5,  39.0, 8.5, 8.0, 41.0, True,  True),
        ( 37.0,  31.0, 8.2, 8.0, 38.0, True,  False),
        (-42.0,  16.0, 7.8, 7.8, 34.0, False, False),
        ( 43.0,  15.0, 8.0, 7.8, 35.0, True,  False),
        (-34.0,  -4.0, 7.5, 7.5, 27.0, False, False),
        ( 35.0,  -3.5, 7.5, 7.5, 28.0, False, False),
    ]
    for i, sp in enumerate(ring3_specs):
        add_city_tower(f'R3_{i}', sp[0], sp[1], sp[2], sp[3], sp[4], 3, neon=sp[5], spire=sp[6])

    # Iconic Glowing City TV Landmark Tower in Ring 3 (`X = -15, Y = 50`)!
    tv_x, tv_y = -15.0, 50.0
    make_cylinder('TV_Base', 2.8, 1.3, 46.0, loc=(tv_x, tv_y, -22.0 + 23.0), mat=m_bldg_c, col=col)
    make_sphere('TV_Pod', 3.4, scale=(1.0, 1.0, 0.58), loc=(tv_x, tv_y, 16.0), mat=ring_mats[3][2], col=col)
    make_cylinder('TV_Ring', 3.8, 3.8, 0.8, loc=(tv_x, tv_y, 16.0), mat=ring_mats[3][0], col=col)
    make_cylinder('TV_Mast', 0.45, 0.14, 15.0, loc=(tv_x, tv_y, 26.0), mat=m_metal, col=col)
    make_sphere('TV_Top', 0.75, loc=(tv_x, tv_y, 33.8), mat=ring_mats[3][2], col=col)

    # Ring 4 (`r ~ 64..92m`, distant metropolis horizon skyline!)
    ring4_specs = [
        (-52.0, 52.0, 9.5, 9.0, 44.0, True,  False),
        (-34.0, 62.0, 10.0, 9.0, 48.0, False, True),
        (-14.0, 68.0, 10.5, 9.2, 52.0, True,  True),
        (  6.0, 70.0, 10.5, 9.2, 54.0, True,  False),
        ( 26.0, 64.0, 10.0, 9.0, 49.0, True,  True),
        ( 46.0, 56.0, 9.5, 9.0, 45.0, False, False),
        ( 60.0, 42.0, 9.0, 8.8, 40.0, True,  False),
        (-60.0, 40.0, 9.0, 8.8, 39.0, True,  False),
        ( 16.0, 80.0, 11.0, 9.0, 47.0, False, False),
        (-24.0, 80.0, 11.0, 9.0, 46.0, True,  False),
    ]
    for i, sp in enumerate(ring4_specs):
        add_city_tower(f'R4_{i}', sp[0], sp[1], sp[2], sp[3], sp[4], 4, neon=sp[5], spire=sp[6])

    # Glowing streetlamp dot ribbons along avenues (assigned by distance to Ring 1..4!)
    for sx in (-16, 0, 16, -32, 32):
        for sy in range(-12, 76, 8):
            r = math.hypot(sx, sy)
            if r < 6.5:
                continue
            ri = 1 if r < 21 else (2 if r < 39 else (3 if r < 62 else 4))
            sl = make_sphere(f'SL_{sx}_{sy}', 0.42, segments=8, rings=6, loc=(sx, sy, -21.0), mat=ring_mats[ri][3], col=col)
            sl.visible_shadow = False

    return ring_vals


def create_rooftop_breaker_box(col):
    """Chunky industrial Rooftop Power Breaker Box (`X = -1.25, Y = 0.25`) + yellow plug & thick power cable!"""
    m_box = make_mat('Brk_Box', '#475569', roughness=0.45, metallic=0.65)
    m_door = make_mat('Brk_Door', '#64748B', roughness=0.38, metallic=0.70)
    m_warn = make_mat('Brk_Warn', '#FACC15', roughness=0.32, emission='#FACC15', emission_strength=0.45)
    m_led_g = make_mat('Brk_Led', '#22C55E', roughness=0.2, emission='#22C55E', emission_strength=5.5)
    m_sock = make_mat('Brk_Sock', '#0F172A', roughness=0.5)
    m_cable = make_mat('Brk_Cable', '#1E293B', roughness=0.55)
    m_plug = make_mat('Brk_Plug', '#F59E0B', roughness=0.30, coat=0.30)
    m_zap = make_mat('Brk_Zap', '#67E8F9', roughness=0.1, emission='#38BDF8', emission_strength=14.0)

    root = make_empty('BreakerBox_root', (-1.18, 0.20, 0.0), rot=(0, 0, math.radians(-22.0)), col=col)
    # Steel pedestal stand + main cabinet (`Z = 0.0 .. 1.48`)
    make_rbox('Brk_stand', (0.48, 0.36, 0.56), bevel=0.03, loc=(0, 0, 0.28), mat=m_box, parent=root, col=col)
    make_rbox('Brk_cab', (0.62, 0.44, 0.92), bevel=0.04, loc=(0, 0, 1.00), mat=m_box, parent=root, col=col)
    make_rbox('Brk_door', (0.54, 0.04, 0.80), bevel=0.02, loc=(0, -0.22, 1.00), mat=m_door, parent=root, col=col)
    # High-voltage warning plate + power LED + chunky socket on right face (`+X` facing Xiaojiu!)
    make_rbox('Brk_warn', (0.26, 0.03, 0.24), bevel=0.02, loc=(0, -0.245, 1.15), mat=m_warn, parent=root, col=col)
    make_sphere('Brk_led', 0.035, loc=(0.18, -0.245, 1.32), mat=m_led_g, parent=root, col=col)
    make_rbox('Brk_sock', (0.08, 0.22, 0.22), bevel=0.02, loc=(0.31, -0.02, 1.02), mat=m_sock, parent=root, col=col)

    # Thick power plug + curved cord (animated cleanly into socket at f 82!)
    plug = make_empty('PowerPlug', (-0.55, -0.08, 1.05), col=col)
    make_rbox('PlugBody', (0.16, 0.13, 0.14), bevel=0.03, loc=(0, 0, 0), mat=m_plug, parent=plug, col=col)
    make_cylinder('PlugProng1', 0.016, 0.016, 0.10, loc=(-0.10, -0.03, 0), rot=(0, math.pi / 2, 0), mat=m_door, parent=plug, col=col)
    make_cylinder('PlugProng2', 0.016, 0.016, 0.10, loc=(-0.10,  0.03, 0), rot=(0, math.pi / 2, 0), mat=m_door, parent=plug, col=col)
    # Cable segment trailing from plug toward Xiaojiu's helmet/copter!
    make_torus_arc('PlugCable', 0.44, 0.024, -math.pi * 0.15, math.pi * 0.72, major_seg=24, loc=(0.38, 0.02, 0.26), rot=(math.radians(90), 0, 0), mat=m_cable, parent=plug, col=col)

    # Electric cyan ZAP spark burst right at the socket (`f 82..96`)
    zap_grp = make_empty('SocketZap', (-0.86, 0.08, 1.02), col=col)
    for zi in range(8):
        ang = zi * (math.pi / 4.0)
        zb = make_rbox(
            f'ZapSpike_{zi}', (0.022, 0.022, 0.34), bevel=0.004,
            loc=(math.cos(ang) * 0.16, -0.05, math.sin(ang) * 0.16),
            rot=(0, ang - math.pi * 0.5, 0),
            mat=m_zap, parent=zap_grp, col=col,
        )
        zb.visible_shadow = False

    return {'box': root, 'plug': plug, 'zap': zap_grp}


def build_scene():
    clear_scene()
    sc = bpy.context.scene
    configure_eevee_studio(
        sc,
        res_x=1080,
        res_y=1920,
        fps=30,
        samples=24,
        motion_blur=True,
        shutter=0.30,
        bloom_strength=0.26,
        bloom_threshold=1.05,
        raytracing=True,
    )
    sc.frame_start = 1
    sc.frame_end = F_END
    sc.view_settings.exposure = -0.05

    setup_night_city_world(sc)

    col_env = ensure_collection('Environment')
    col_char = ensure_collection('Xiaojiu')
    col_fx = ensure_collection('PowerFX')
    col_cam = ensure_collection('CameraAndLights')

    ring_vals = build_night_metropolis(col_env)
    breaker = create_rooftop_breaker_box(col_fx)

    # Starry night sky dots organically scattered far overhead
    m_star = make_mat('NightStar', '#FFFBEB', roughness=0.2, emission='#E0F2FE', emission_strength=3.6)
    star_specs = [
        (-38, 92, 62, 0.20), (-26, 88, 74, 0.14), (-14, 96, 56, 0.24), (-4, 90, 82, 0.16),
        (  9, 94, 68, 0.22), ( 22, 86, 78, 0.15), ( 34, 92, 58, 0.19), (44, 88, 70, 0.13),
        (-31, 95, 48, 0.16), ( 17, 96, 50, 0.18), (-19, 91, 66, 0.12), ( 3, 93, 54, 0.15),
    ]
    for si, (sx, sy, sz, sr) in enumerate(star_specs):
        st = make_sphere(f'Star_{si}', sr, segments=8, rings=6, loc=(sx, sy, sz), mat=m_star, col=col_env)
        st.visible_shadow = False

    # Cool blue-indigo moonlight + rooftop key fill (rooftop local lights dim slightly when Ring 0 trips!)
    add_light('MoonKey', 'SUN', energy=1.05, color='#8FB8F0', loc=(8, -10, 16), rot=(math.radians(48), math.radians(-16), math.radians(26)), col=col_cam)
    roof_lt = add_light('RoofFill', 'AREA', energy=115.0, color='#A5C4EC', loc=(-2.0, -3.2, 3.8), rot=(math.radians(60), 0, math.radians(-22)), size=4.0, col=col_cam)
    zap_lt = add_light('ZapLight', 'POINT', energy=0.0, color='#38BDF8', loc=(-0.7, -0.3, 1.3), col=col_cam)

    # Xiaojiu wearing Full-Wrap Iron Helmet + Bamboo Copter (hair hidden!)
    xj = create_xiaojiu_v4('XJ', col=col_char)
    vis_tree(xj['hair_grp'], 1, False)
    helmet = create_iron_helmet('IronHelmetS06', col=col_char, parent=xj['head_squash'], loc=(0.0, 0.0, 0.235))

    # Oversized `5000mAh` battery pack on copter base (`f 1..64`) — drains to dead 0% with ZERO explosion!
    batt = create_battery_pack('Batt5000', col=col_fx, parent=helmet['root'], loc=(0.16, -0.02, 0.40))

    # Expanding Electric Cyan Blackout Wave Torus (`f 92..172`, radius 1m -> 95m!)
    m_wave = make_mat('BlackoutWaveMat', '#38BDF8', roughness=0.1, emission='#38BDF8', emission_strength=9.5, alpha=0.72)
    wave_ring = make_torus_arc('BlackoutWave', 1.0, 0.045, 0, math.pi * 2.0, major_seg=64, loc=(0, 0, -2.5), mat=m_wave, col=col_fx)
    wave_ring.visible_shadow = False

    # Lonely tiny glowing yellow beacon on Xiaojiu's helmet rotor so viewer still spots him from high altitude after total blackout!
    m_tiny_glow = make_mat('TinyCopterGlow', '#FDE047', roughness=0.15, emission='#FACC15', emission_strength=10.0)
    rooftop_dot = make_sphere('RooftopBeaconDot', 0.32, segments=12, rings=8, loc=(0.0, 0.0, 2.05), mat=m_tiny_glow, col=col_fx)
    rooftop_dot.visible_shadow = False

    cam_data = bpy.data.cameras.new('Cam_Shot06')
    cam_data.lens = 50.0
    cam_data.clip_start = 0.05
    cam_data.clip_end = 450.0
    cam_data.dof.use_dof = False
    cam = bpy.data.objects.new('Cam_Shot06', cam_data)
    col_cam.objects.link(cam)
    sc.camera = cam

    # Exact blackout trigger frames for Ring 0..4 as cyan wave expands!
    ring_trip_f = (98, 112, 126, 140, 154)
    rotor_ang = 0.0

    for f in range(1, F_END + 1):
        # ======================== CAMERA CHOREOGRAPHY ========================
        if f <= 64:
            # Beat 6A: Crisp 50mm close-up watching 5000mAh battery drain 100% -> 0% in 0.71s and die!
            t_a = smoothstep(1, 34, f)
            aim_cam(
                cam,
                (0.05, lerp(-2.22, -2.02, t_a), lerp(1.60, 1.66, t_a)),
                (0.04, 0.0, 1.56),
                roll_deg=0.0,
                lens=lerp(48.0, 52.0, t_a),
                frame=f,
            )
        elif f <= 92:
            # Beat 6B: Snappy pull-back to 30mm medium-wide framing Xiaojiu + Rooftop Breaker Box!
            t_b = ease_out_cubic(65, 74, f)
            sh = 0.055 * math.exp(-max(0, f - 82) * 0.25) if f >= 82 else 0.0
            aim_cam(
                cam,
                (lerp(0.05, -0.35, t_b) + sh * math.sin(f * 5.0), lerp(-2.02, -3.55, t_b), lerp(1.66, 1.55, t_b) + sh * math.cos(f * 4.5)),
                (lerp(0.04, -0.48, t_b), 0.0, lerp(1.56, 1.25, t_b)),
                roll_deg=0.0,
                lens=lerp(52.0, 30.0, t_b),
                frame=f,
            )
        else:
            # Beat 6C: EPIC AERIAL ZOOM-OUT & CLIMB revealing the entire glowing metropolis blacking out ring-by-ring!
            t_z = smoothstep(93, 168, f)
            t_pow = t_z ** 1.45  # accelerating zoom-out feel!
            cx = lerp(-0.35, 4.0, t_z)
            cy = lerp(-3.55, -54.0, t_pow)
            cz = lerp(1.55, 46.0, t_pow)
            ty = lerp(0.0, 26.0, t_z)
            tz = lerp(1.25, -4.0, t_z)
            aim_cam(cam, (cx, cy, cz), (0.0, ty, tz), roll_deg=0.0, lens=lerp(30.0, 21.0, t_z), frame=f)

        # ======================== BATTERY 0.71s DRAIN -> DEAD (`f 1..64`) ========================
        show_batt = (f <= 64)
        vis_tree(batt['root'], f, show_batt)
        if show_batt:
            t_pl = ease_out_cubic(1, 10, f)
            # No bloating/explosion! Instead once dead (`f >= 35`), battery tilts limply sideways!
            t_dead = ease_out_cubic(35, 44, f)
            key_transform(
                batt['root'], f,
                loc=(lerp(0.50, 0.16, t_pl) + 0.04 * t_dead, -0.02, lerp(0.55, 0.40, t_pl) - 0.05 * t_dead),
                rot=(0.0, math.radians(lerp(-16, -6, t_pl) + 28.0 * t_dead), 0.0),
                scale=(1.0, 1.0, 1.0),
            )
            # 4 LED charge bars drain cleanly `100% -> 0%` over EXACT 21 frames (`f 12 -> 17 -> 22 -> 28 -> 33`)!
            for bi, bar in enumerate(batt['bars']):
                if f < 33:
                    bar_on = (f < 12 + (3 - bi) * 5 + 4)
                else:
                    # Dead battery: only faint sad slow red blink on bar 0 (`0%` empty icon feel!)
                    bar_on = (bi == 0 and ((f - 33) % 10 < 4))
                vis_tree(bar, f, bar_on)
            # Zero overheat glow — stays sleek dark slate!
            batt['hot_val'].outputs[0].default_value = 0.0
            batt['hot_val'].outputs[0].keyframe_insert('default_value', frame=f)

        # ======================== PLUG-IN & ELECTRIC ZAP (`f 65..186`) ========================
        show_plug = (f >= 65)
        vis_tree(breaker['plug'], f, show_plug)
        if show_plug:
            t_jam = ease_out_cubic(74, 82, f)
            px = lerp(-0.42, -0.84, t_jam)
            pz = lerp(1.12, 1.02, t_jam)
            key_transform(breaker['plug'], f, loc=(px, 0.06, pz), rot=(0, 0, math.radians(-22.0)))

        show_zap = (82 <= f <= 95)
        vis_tree(breaker['zap'], f, show_zap)
        if show_zap:
            zsc = (0.7 + 0.55 * ((f % 2) == 0)) * (1.0 - smoothstep(89, 95, f))
            key_transform(breaker['zap'], f, loc=(-0.86, 0.08, 1.02), rot=(0, math.radians(f * 35), 0), scale=(max(0.01, zsc), max(0.01, zsc), max(0.01, zsc)))
            zap_lt.data.energy = 420.0 * zsc
        else:
            zap_lt.data.energy = 0.0
        zap_lt.data.keyframe_insert('energy', frame=f)

        # ======================== BAMBOO COPTER ROTOR SPIN ========================
        if 12 <= f <= 33:
            rotor_ang += math.radians(102.0)
            b_sc = 1.0
        elif 34 <= f <= 46:
            # Sputtering die-down coasting to a pathetic halt!
            rotor_ang += math.radians(lerp(35.0, 0.0, smoothstep(34, 46, f)))
            b_sc = 0.01
        elif f >= 82:
            # Plugged into city power grid -> hyper-spinning until final blackout!
            rotor_ang += math.radians(118.0 if f < 164 else 16.0)
            b_sc = 1.0 if f < 164 else 0.01
        else:
            b_sc = 0.01
        key_transform(helmet['copter']['rotor'], f, rot=(0.0, 0.0, rotor_ang))
        key_transform(helmet['copter']['blur_disc'], f, scale=(b_sc, b_sc, 1.0))

        # ======================== RADIAL CITY BLACKOUT WAVE (`f 92..156`) ========================
        show_wave = (92 <= f <= 156)
        vis_tree(wave_ring, f, show_wave)
        if show_wave:
            tw = smoothstep(92, 156, f)
            rad_sc = lerp(2.0, 92.0, tw ** 1.15)
            key_transform(wave_ring, f, loc=(0, 0, lerp(1.2, 6.0, tw)), scale=(rad_sc, rad_sc, 0.45))

        # Lonely glowing yellow dot appears once camera pulls far away so Xiaojiu's rooftop stays readable in dark city!
        show_dot = (f >= 112)
        vis_tree(rooftop_dot, f, show_dot)
        if show_dot:
            dsc = lerp(0.4, 2.2, smoothstep(112, 165, f))
            key_transform(rooftop_dot, f, loc=(0.0, 0.0, 2.2), scale=(dsc, dsc, dsc))

        # Switch off the 5 concentric city rings with crisp 2-frame electric flicker right as wave passes!
        for ri, tf in enumerate(ring_trip_f):
            if f < tf - 2:
                val = 1.0
            elif f == tf - 2:
                val = 0.25
            elif f == tf - 1:
                val = 1.35
            else:
                val = 0.0
            for vnode in ring_vals[ri]:
                vnode.outputs[0].default_value = val
                vnode.outputs[0].keyframe_insert('default_value', frame=f)

        # Rooftop local fill dims when Ring 0 trips (`f 98`)
        roof_lt.data.energy = 115.0 if f < 98 else 26.0
        roof_lt.data.keyframe_insert('energy', frame=f)

        # ======================== XIAOJIU ACTING ========================
        if f <= 33:
            # Confidently plugs battery in, watches excitedly as rotor revs!
            t_arm = 1.0 - smoothstep(10, 18, f)
            pose = {
                'pelvis_loc': (0.0, 0.0, 0.64),
                'pelvis': (0, 0, 0), 'torso': (0, 0, 0), 'chest': (0, 0, 0), 'neck': (0, 0, 0), 'head': (-6, 0, 0),
                'shoulder_L': (-10, -10, 0), 'elbow_L': (-18, 0, 0), 'hand_L': (0, 0, 0),
                'shoulder_R': (lerp(-18, -10, 1 - t_arm), lerp(142, 12, 1 - t_arm), 0),
                'elbow_R': (0, lerp(48, 0, 1 - t_arm), 0), 'hand_R': (0, 0, 0),
                'hip_L': (0, 0, 0), 'knee_L': (0, 0, 0), 'foot_L': (0, 0, 0),
                'hip_R': (0, 0, 0), 'knee_R': (0, 0, 0), 'foot_R': (0, 0, 0),
            }
            apply_body_pose_v4(xj, pose, f)
            set_face_v4(xj, f, mouth='happy_open' if f < 24 else 'shock_o', mouth_scale=(0.88, 1.0, 0.80), eye_scale=1.12, gaze=(0.0, 0.04), brow_L=(0.012, 0.06), brow_R=(0.012, -0.06), sweat=1 if f >= 24 else 0)
        elif f <= 64:
            # Dead 0% battery! Slumps arms out in pure "Seriously?! 0.71s?!" disbelief!
            t_sl = ease_out_cubic(34, 44, f)
            pose = {
                'pelvis_loc': (0.0, 0.0, lerp(0.64, 0.60, t_sl)),
                'pelvis': (0, 0, 0), 'torso': (lerp(0, 8, t_sl), 0, 0), 'chest': (0, 0, 0), 'neck': (0, 0, 0),
                'head': (lerp(-6, 8, t_sl), 0, 0),
                'shoulder_L': (-22 * t_sl, lerp(-10, -42, t_sl), 0), 'elbow_L': (-28, 0, 0), 'hand_L': (0, 0, 0),
                'shoulder_R': (-22 * t_sl, lerp(12, 42, t_sl), 0), 'elbow_R': (-28, 0, 0), 'hand_R': (0, 0, 0),
                'hip_L': (0, 0, 0), 'knee_L': (0, 0, 0), 'foot_L': (0, 0, 0),
                'hip_R': (0, 0, 0), 'knee_R': (0, 0, 0), 'foot_R': (0, 0, 0),
            }
            apply_body_pose_v4(xj, pose, f)
            set_face_v4(xj, f, mouth='shock_o', mouth_scale=(0.78, 1.0, 0.72), eye_scale=1.15, pupil_scale=0.80, gaze=(0.0, 0.0), brow_L=(-0.010, -0.18), brow_R=(-0.010, 0.18), sweat=2)
        else:
            # Turns left toward Rooftop Breaker Box, jams plug in (`f 74..82`), then recoils as whole city blacks out!
            t_turn = ease_out_cubic(65, 75, f)
            t_jam = ease_out_cubic(74, 82, f)
            pose = {
                'pelvis_loc': (lerp(0.0, -0.25, t_turn), 0.0, 0.64),
                'pelvis': (0, 0, lerp(0, -34, t_turn)), 'torso': (6, 0, 0), 'chest': (0, 0, 0), 'neck': (0, 0, 0),
                'head': (0, 0, lerp(0, -14, t_turn)),
                'shoulder_L': (lerp(-20, -78, t_jam), -16, 0), 'elbow_L': (-20, 0, 0), 'hand_L': (0, 0, 0),
                'shoulder_R': (lerp(-20, -86, t_jam), 18, 0), 'elbow_R': (-16, 0, 0), 'hand_R': (0, 0, 0),
                'hip_L': (6, 0, 0), 'knee_L': (8, 0, 0), 'foot_L': (0, 0, 0),
                'hip_R': (-6, 0, 0), 'knee_R': (8, 0, 0), 'foot_R': (0, 0, 0),
            }
            apply_body_pose_v4(xj, pose, f)
            set_face_v4(xj, f, mouth='scream_huge' if f >= 82 else 'grit', mouth_scale=(0.95, 1.0, 0.85), eye_scale=1.22, pupil_scale=0.76, brow_L=(0.02, 0.25), brow_R=(0.02, -0.25), sweat=2)

    out_blend = BLEND_DIR / 'shot06_battery_boom.blend'
    bpy.ops.wm.save_as_mainfile(filepath=str(out_blend))
    print(f'[Shot 06 V2 Blackout] Saved {out_blend}')

    # Fast QA stills across all 3 beats (battery drain, plug-in zap, mid-wave blackout, full dark city!)
    sc.render.resolution_percentage = 40
    sc.eevee.taa_render_samples = 6
    if hasattr(sc.eevee, 'use_raytracing'):
        sc.eevee.use_raytracing = False
    for qf in (20, 50, 84, 128, 166):
        sc.frame_set(qf)
        sc.render.filepath = str(QA_DIR / f'qa_f{qf:03d}.png')
        bpy.ops.render.render(write_still=True)

    sc.render.resolution_percentage = 100
    sc.eevee.taa_render_samples = 24
    if hasattr(sc.eevee, 'use_raytracing'):
        sc.eevee.use_raytracing = True
    bpy.ops.wm.save_as_mainfile(filepath=str(out_blend))
    print('[Shot 06 V2 Blackout] QA complete!')


if __name__ == '__main__':
    build_scene()
