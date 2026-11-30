"""EP04 Scene B: Stairwell Nose-Swipe + Campus Track + E-Scooter + Shaking City + Pebble Nuclear Soul Launch!
Frames 632..1449 (S06..S11, Dual-Aspect 9:16 & 16:9).

5 Distinct Richly-Built Stylized Pixar Worlds (separated cleanly along X=0, 45, 90, 140):
- S06 (f=632..793,   X=0):   Sunlit Dorm Stairwell -> tumbles down steps, phone BOOPS NOSE x3 (x512->x1024->x2048!) -> intact 1% phone slides out!
- S07 (f=794..928,   X=45):  Vibrant 400m Campus Track -> Hover-Xiaojiu zooms 120 km/h past stunned orange-jersey Runner!
- S08 (f=929..1054,  X=90):  Sunny Campus Gate Street -> stalled pastel E-Scooter gets instant 100% wireless supercharge & blasts off!
- S09 (f=1055..1157, X=140): Stylized City Avenue -> traffic lights, street lamps & parked cars bounce wildly to Xiaojiu's x1.04M leg vibration!
- S10 (f=1158..1258, X=140): Macro Foreshadowing -> tiny 4cm grey pebble on asphalt + pinpoint-pupil terror face!
- S11 (f=1259..1449, X=140): TING! -> Expanding Cyber B&W TV-Static Nuclear Shockwave -> Glowing Ghost Soul shoots ahead of Rocket-Xiaojiu through clouds!
"""
import math
import sys
from pathlib import Path
import bpy
from mathutils import Vector

SRC_DIR = Path(__file__).resolve().parent
ROOT = SRC_DIR.parent
TEX_DIR = ROOT / 'frames' / 'textures_act1'
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from b_utils import (
    clear_scene,
    configure_eevee_studio,
    ensure_collection,
    set_world_bg,
    make_mat,
    make_empty,
    make_rbox,
    make_sphere,
    make_cylinder,
    make_capsule,
    make_torus_arc,
    add_light,
    make_camera,
    aim_object_at,
    key_transform,
    key_visible,
)
from rig_xiaojiu_v3 import (
    create_xiaojiu_v3,
    set_leg_mode,
    set_tv_static,
    set_elec_arcs_vis,
    set_face_v3,
    apply_body_pose_v3,
)
from world_dorm_act1 import (
    _make_tile_mat,
    _make_emissive_img_mat,
    _make_uv_plane,
    create_hero_phone_v2,
)
from npc_characters import create_stylized_npc, create_xiaojiu_soul


def parse_args():
    argv = sys.argv[sys.argv.index('--') + 1 :] if '--' in sys.argv else []
    proofs = '--proofs' in argv
    aspect = '9x16'
    if '--aspect' in argv:
        aspect = argv[argv.index('--aspect') + 1]
    f_start, f_end = 632, 1449
    if '--start' in argv:
        f_start = int(argv[argv.index('--start') + 1])
    if '--end' in argv:
        f_end = int(argv[argv.index('--end') + 1])
    samples = 16
    if '--samples' in argv:
        samples = int(argv[argv.index('--samples') + 1])
    return aspect, proofs, f_start, f_end, samples


def _iter_fcurves(ad):
    if not ad or not ad.action:
        return []
    act = ad.action
    if hasattr(act, 'fcurves'):
        return list(act.fcurves)
    fcs = []
    if hasattr(act, 'layers'):
        for lyr in act.layers:
            for st in lyr.strips:
                if hasattr(st, 'channelbags'):
                    for b in st.channelbags:
                        fcs.extend(b.fcurves)
    return fcs


def make_cam_step_cut(cam, f_cut):
    for ad in (cam.animation_data, cam.data.animation_data):
        for fc in _iter_fcurves(ad):
            for kp in fc.keyframe_points:
                if abs(kp.co.x - (f_cut - 1)) < 0.01:
                    kp.interpolation = 'CONSTANT'


def set_vis_tree(obj, vis, frame):
    key_visible(obj, frame, vis)
    for ch in obj.children:
        set_vis_tree(ch, vis, frame)


def set_phone_screen(phone, active_key, frame):
    for k, obj in phone['screens'].items():
        key_visible(obj, frame, k == active_key)


def set_cam_key(cam, frame, loc, look_at, lens=28.0, dof_dist=None, fstop=3.5):
    cam.location = Vector(loc)
    aim_object_at(cam, look_at)
    cam.data.lens = lens
    cam.keyframe_insert('location', frame=frame)
    cam.keyframe_insert('rotation_euler', frame=frame)
    cam.data.keyframe_insert('lens', frame=frame)
    cam.data.dof.use_dof = dof_dist is not None
    cam.data.dof.focus_distance = dof_dist if dof_dist is not None else 5.0
    cam.data.dof.aperture_fstop = fstop if dof_dist is not None else 8.0
    cam.data.dof.keyframe_insert('use_dof', frame=frame)
    cam.data.dof.keyframe_insert('focus_distance', frame=frame)
    cam.data.dof.keyframe_insert('aperture_fstop', frame=frame)


# =============================================================================
# WORLD BUILDERS (STAIRWELL, CAMPUS TRACK, CAMPUS GATE + E-SCOOTER, CITY AVENUE)
# =============================================================================
def build_stairwell_world(col, ox=0.0):
    root = make_empty('StairwellWorld', (ox, 0, 0), col=col)
    m_step = _make_tile_mat('StairTile', '#E2E8F0', '#94A3B8', scale=2.5, roughness=0.22, coat=0.45, bump_str=0.14)
    m_nosing = make_mat('StairNosing', '#F59E0B', roughness=0.35, coat=0.25)
    m_wall = make_mat('StairWall', '#F8FAFC', roughness=0.58)
    m_wain = make_mat('StairWain', '#BAE6FD', roughness=0.48)
    m_rail = make_mat('StairRail', '#0EA5E9', roughness=0.28, metallic=0.65)
    m_win = make_mat('StairWinSky', '#FEF9C3', roughness=0.1, emission='#FEF3C7', emission_strength=4.5)

    # Top landing (Y=+1.5..+3.5, Z=2.40), 12 crisp steps descending along -Y from (Y=+1.5, Z=2.4) -> (Y=-3.3, Z=0.0), bottom lobby floor (Y=-3.3..-9.0, Z=0.0)
    make_rbox('TopLand', (3.4, 2.4, 0.25), bevel=0.01, loc=(0, 2.7, 2.275), mat=m_step, parent=root, col=col)
    for i in range(12):
        sy = 1.30 - i * 0.40
        sz = 2.20 - i * 0.20
        make_rbox(f'Step_{i}', (3.2, 0.44, sz + 0.20), bevel=0.012, loc=(0, sy, (sz + 0.20) * 0.5 - 0.10), mat=m_step, parent=root, col=col)
        make_rbox(f'StepNose_{i}', (3.18, 0.045, 0.018), bevel=0.004, loc=(0, sy - 0.205, sz + 0.102), mat=m_nosing, parent=root, col=col)
    make_rbox('LobbyFloor', (6.0, 7.5, 0.20), bevel=0.01, loc=(0, -6.9, -0.10), mat=m_step, parent=root, col=col)

    # Stairwell walls + turquoise safety handrails + readable '4F 楼梯间' sign!
    for sx in (-1, 1):
        make_rbox(f'StairWall_{sx}', (0.18, 14.0, 6.2), bevel=0.01, loc=(sx * 1.72, -2.0, 2.8), mat=m_wall, parent=root, col=col)
        make_rbox(f'StairWain_{sx}', (0.04, 13.8, 1.35), bevel=0.01, loc=(sx * 1.61, -2.0, 1.25), rot=(math.radians(-26.5), 0, 0), mat=m_wain, parent=root, col=col)
        make_cylinder(f'RailBar_{sx}', 0.028, 0.028, 5.8, loc=(sx * 1.46, -0.9, 2.02), rot=(math.radians(63.5), 0, 0), mat=m_rail, parent=root, col=col)
    make_rbox('StairBackWall', (3.8, 0.20, 6.2), bevel=0.01, loc=(0, 3.85, 2.8), mat=m_wall, parent=root, col=col)
    # Bright window on back wall
    w = make_rbox('StairBackWin', (1.8, 0.06, 1.6), bevel=0.01, loc=(0, 3.72, 4.0), mat=m_win, parent=root, col=col)
    w.visible_shadow = False
    sign_p = TEX_DIR / 'sign_stairs.png'
    if sign_p.exists():
        ms = _make_emissive_img_mat('SignStairsMat', sign_p, emission_strength=0.25, roughness=0.35)
        _make_uv_plane('SignStairs', 0.92, 0.46, loc=(0.0, 3.68, 2.95), rot=(math.pi / 2, 0, 0), mat=ms, parent=root, col=col)

    # Bright sunlit stairwell lights (clean shadow count!)
    lk = add_light('StairKey', 'AREA', energy=340.0, color='#FFF4DC', loc=(ox - 0.8, -2.8, 4.8), size=2.4, col=col)
    aim_object_at(lk, (ox, -1.2, 1.0))
    lf = add_light('StairFill', 'AREA', energy=160.0, color='#BAE6FD', loc=(ox + 1.0, -5.8, 2.4), size=2.2, col=col)
    lf.data.use_shadow = False
    aim_object_at(lf, (ox, -2.5, 0.6))
    return root


def build_campus_track_world(col, ox=45.0):
    """Rich Pixar-Grade Campus 400m Track Stadium: red lanes, hurdles, soccer infield + goal + ball,
    '大学田径场 · 严禁超速' banner, colorful bunting flags, floodlight towers, pastel campus building, multi-puff trees & clouds!"""
    root = make_empty('CampusTrackWorld', (ox, 0, 0), col=col)
    m_track = make_mat('RedRubberTrack', '#DC2626', roughness=0.65)
    m_line = make_mat('TrackWhiteLine', '#F8FAFC', roughness=0.42)
    m_grass = make_mat('InfieldGrass', '#22C55E', roughness=0.76)
    m_grass_d = make_mat('InfieldGrassDark', '#16A34A', roughness=0.78)
    m_stand = make_mat('BleacherConc', '#CBD5E1', roughness=0.58)
    m_seat_b = make_mat('SeatBlue', '#0284C7', roughness=0.42)
    m_sky = make_mat('CloudWhite', '#FFFFFF', roughness=0.85, emission='#F8FAFC', emission_strength=0.45)
    m_tree_t = make_mat('TreeTrunk', '#92400E', roughness=0.75)
    m_tree_l1 = make_mat('TreeCrown1', '#16A34A', roughness=0.62)
    m_tree_l2 = make_mat('TreeCrown2', '#4ADE80', roughness=0.60)
    m_bld = make_mat('CampusBldCream', '#FEF3C7', roughness=0.52)
    m_roof = make_mat('CampusBldRoof', '#EA580C', roughness=0.50)
    m_win = make_mat('CampusWinBlue', '#7DD3FC', roughness=0.14, coat=0.8, emission='#BAE6FD', emission_strength=0.35)
    m_steel = make_mat('StadiumSteel', '#64748B', roughness=0.28, metallic=0.75)
    m_flood = make_mat('FloodlightGlow', '#FEF9C3', roughness=0.1, emission='#FEF08A', emission_strength=8.0)
    m_hurdle = make_mat('HurdleRed', '#EF4444', roughness=0.35)
    m_flags = [
        make_mat('FlagRed', '#F43F5E', roughness=0.45),
        make_mat('FlagYel', '#FACC15', roughness=0.45),
        make_mat('FlagCyan', '#38BDF8', roughness=0.45),
        make_mat('FlagMint', '#34D399', roughness=0.45),
    ]

    # 34m red rubber track + crisp white lane dividers + starting blocks + sports hurdles!
    make_rbox('TrackSurface', (8.5, 36.0, 0.20), bevel=0.01, loc=(0, -8.0, -0.10), mat=m_track, parent=root, col=col)
    for lx in (-3.2, -1.6, 0.0, 1.6, 3.2):
        make_rbox(f'LaneLine_{lx}', (0.09, 35.8, 0.014), bevel=0.002, loc=(lx, -8.0, 0.007), mat=m_line, parent=root, col=col)
    # White infield safety curb & fence along X=-4.25
    make_rbox('TrackCurb', (0.18, 35.8, 0.14), bevel=0.02, loc=(-4.25, -8.0, 0.07), mat=m_line, parent=root, col=col)
    for fy in range(-22, 10, 4):
        make_cylinder(f'FencePost_{fy}', 0.04, 0.04, 1.05, loc=(-4.35, fy, 0.52), mat=m_line, parent=root, col=col)
    make_rbox('FenceRailTop', (0.05, 34.0, 0.05), bevel=0.01, loc=(-4.35, -8.0, 1.02), mat=m_line, parent=root, col=col)
    # Colorful sports-day pennant flags along the infield fence!
    for fi, fy in enumerate(range(-18, 8, 1)):
        make_rbox(f'Pennant_{fi}', (0.04, 0.36, 0.26), bevel=0.02, loc=(-4.35, fy, 0.86), rot=(0.08 * (fi % 2 - 0.5), 0, 0), mat=m_flags[fi % 4], parent=root, col=col)

    # Sports track hurdles in far-left outer lane (-2.4)
    for hy in (-1.5, -7.2, -13.5):
        for hx in (-2.95, -1.85):
            make_cylinder(f'HurdLeg_{hy}_{hx}', 0.025, 0.025, 0.72, loc=(hx, hy, 0.36), mat=m_line, parent=root, col=col)
        make_rbox(f'HurdBar_{hy}', (1.18, 0.05, 0.11), bevel=0.01, loc=(-2.4, hy, 0.72), mat=m_hurdle, parent=root, col=col)

    # Lush striped green soccer midfield + white markings + 3D soccer goal + soccer ball!
    make_rbox('Infield', (20.0, 38.0, 0.20), bevel=0.01, loc=(-14.2, -8.0, -0.105), mat=m_grass, parent=root, col=col)
    for si in range(6):
        make_rbox(f'GrassStripe_{si}', (19.6, 3.0, 0.010), bevel=0.002, loc=(-14.2, 4.0 - si * 6.0, 0.004), mat=m_grass_d, parent=root, col=col)
    make_rbox('FieldSideLine', (0.12, 24.0, 0.014), bevel=0.002, loc=(-5.8, -6.5, 0.008), mat=m_line, parent=root, col=col)
    make_rbox('FieldMidLine', (14.0, 0.12, 0.014), bevel=0.002, loc=(-12.8, -6.5, 0.008), mat=m_line, parent=root, col=col)
    cc = make_torus_arc('FieldCenterRing', 2.4, 0.06, 0, math.pi * 2, major_seg=36, loc=(-11.2, -6.5, 0.012), mat=m_line, parent=root, col=col)
    cc.visible_shadow = False
    # 3D White Soccer Goal in visible background (-8.8, -2.5) + Soccer Ball!
    make_cylinder('GoalPostL', 0.055, 0.055, 2.1, loc=(-10.6, -2.2, 1.05), mat=m_line, parent=root, col=col)
    make_cylinder('GoalPostR', 0.055, 0.055, 2.1, loc=(-7.4, -2.2, 1.05), mat=m_line, parent=root, col=col)
    make_rbox('GoalCrossbar', (3.32, 0.11, 0.11), bevel=0.02, loc=(-9.0, -2.2, 2.10), mat=m_line, parent=root, col=col)
    make_rbox('GoalBackBar', (3.30, 0.07, 0.07), bevel=0.01, loc=(-9.0, -1.1, 0.06), mat=m_line, parent=root, col=col)
    make_sphere('SoccerBall', 0.18, segments=20, rings=14, loc=(-6.2, -6.8, 0.18), mat=m_line, parent=root, col=col)

    # Readable Campus Track Banner ('大学田径场 · 严禁超速') angled cleanly toward camera!
    sign_tr = TEX_DIR / 'sign_track.png'
    if sign_tr.exists():
        bn_piv = make_empty('TrackBannerPiv', (-4.8, -3.5, 0.0), rot=(0, 0, math.radians(52.0)), parent=root, col=col)
        for sx in (-1.35, 1.35):
            make_cylinder(f'TrBanPost_{sx}', 0.05, 0.05, 2.35, loc=(sx, 0, 1.18), mat=m_line, parent=bn_piv, col=col)
        make_rbox('TrBanBack', (3.0, 0.10, 0.98), bevel=0.03, loc=(0, 0.04, 1.92), mat=m_line, parent=bn_piv, col=col)
        m_trb = _make_emissive_img_mat('TrackBannerMat', sign_tr, emission_strength=0.45, roughness=0.35)
        bp = _make_uv_plane('TrBanFace', 2.86, 0.88, loc=(0, -0.02, 1.92), rot=(math.pi / 2, 0, 0), mat=m_trb, parent=bn_piv, col=col)
        bp.visible_shadow = False

    # Visible Pastel College Teaching Building + Clock Roof + Tall Stadium Floodlight Towers in background (-X, +Y)!
    bld = make_empty('CampusBuilding', (-16.8, -1.5, 0.0), parent=root, col=col)
    make_rbox('CampusBldMain', (5.5, 18.0, 6.2), bevel=0.14, loc=(0, 0, 3.1), mat=m_bld, parent=bld, col=col)
    make_rbox('CampusBldRoof', (6.0, 18.6, 0.85), bevel=0.10, loc=(0, 0, 6.45), mat=m_roof, parent=bld, col=col)
    for wz in (2.0, 4.2):
        for wy in (-6.5, -3.2, 0.0, 3.2, 6.5):
            make_rbox(f'CWin_{wz}_{wy}', (0.12, 2.1, 1.15), bevel=0.02, loc=(2.76, wy, wz), mat=m_win, parent=bld, col=col)
    # 2 Tall Stadium Floodlight Towers rising into the visible sky!
    for ti, (tx, ty) in enumerate([(-11.8, 3.5), (-13.2, -9.8)]):
        make_cylinder(f'FloodPole_{ti}', 0.14, 0.22, 8.2, loc=(tx, ty, 4.1), mat=m_steel, parent=root, col=col)
        make_rbox(f'FloodHead_{ti}', (0.55, 2.1, 1.05), bevel=0.06, loc=(tx + 0.35, ty, 8.2), rot=(0, math.radians(24.0), math.radians(-22.0)), mat=m_steel, parent=root, col=col)
        fl = make_rbox(f'FloodPanel_{ti}', (0.12, 1.85, 0.82), bevel=0.02, loc=(tx + 0.62, ty, 8.1), rot=(0, math.radians(24.0), math.radians(-22.0)), mat=m_flood, parent=root, col=col)
        fl.visible_shadow = False

    # Stadium bleachers on +X side (for wide 16:9 side framing)
    for bi in range(4):
        make_rbox(f'Bleach_{bi}', (0.75, 28.0, 0.45), bevel=0.02, loc=(5.4 + bi * 0.72, -8.0, 0.22 + bi * 0.42), mat=m_stand, parent=root, col=col)
        make_rbox(f'Seat_{bi}', (0.36, 26.5, 0.14), bevel=0.02, loc=(5.25 + bi * 0.72, -8.0, 0.50 + bi * 0.42), mat=m_seat_b, parent=root, col=col)

    # Lush multi-puff stylized trees lining the campus backdrop (visible in camera!) + fluffy sky clouds in +Y/-X sky!
    for ti, (tx, ty, sc) in enumerate([(-12.2, 6.2, 1.15), (-12.8, 0.2, 1.05), (-12.5, -5.8, 1.20), (-13.0, -12.5, 1.10), (-5.2, 3.2, 0.95)]):
        make_cylinder(f'TrTrunk_{ti}', 0.20 * sc, 0.28 * sc, 1.9 * sc, loc=(tx, ty, 0.95 * sc), mat=m_tree_t, parent=root, col=col)
        make_sphere(f'TrTopA_{ti}', 1.10 * sc, segments=28, rings=18, loc=(tx, ty, 2.55 * sc), mat=m_tree_l1, parent=root, col=col)
        make_sphere(f'TrTopB_{ti}', 0.85 * sc, segments=24, rings=16, loc=(tx + 0.65 * sc, ty - 0.35 * sc, 2.25 * sc), mat=m_tree_l2, parent=root, col=col)
        make_sphere(f'TrTopC_{ti}', 0.80 * sc, segments=24, rings=16, loc=(tx - 0.55 * sc, ty + 0.45 * sc, 2.30 * sc), mat=m_tree_l2, parent=root, col=col)
    # Fluffy smooth clouds in the VISIBLE sky (+Y / -X)!
    for ci, (cx, cy, cz, sc) in enumerate([(-10, 12, 8.8, 1.45), (-2, 15, 10.2, 1.65), (-16, 4, 9.6, 1.35)]):
        for dx, dz, r in [(0, 0, 1.25), (-1.15, -0.22, 0.92), (1.15, -0.20, 0.98)]:
            c = make_sphere(f'Cloud_{ci}_{dx}', r * sc, segments=28, rings=18, loc=(cx + dx * sc, cy, cz + dz * sc), mat=m_sky, parent=root, col=col)
            c.visible_shadow = False

    lk = add_light('TrackSun', 'AREA', energy=1600.0, color='#FFF6E0', loc=(ox - 8.0, -4.0, 13.0), size=7.0, col=col)
    aim_object_at(lk, (ox - 2.0, -7.5, 0.8))
    lf = add_light('TrackSkyFill', 'AREA', energy=520.0, color='#BAE6FD', loc=(ox + 7.0, -12.0, 8.5), size=8.0, col=col)
    lf.data.use_shadow = False
    aim_object_at(lf, (ox - 2.0, -7.5, 0.8))
    return root


def build_scooter_gate_world(col, ox=90.0):
    """Rich Sunny University Gate Street: Milk Tea Shop, 24H Convenience Store, Campus Gate Arch & Security Booth,
    Extra Parked Pastel Scooters, Charging Pile, Street Lamps, Multi-Puff Trees, Clouds & Hero Mint E-Scooter!"""
    root = make_empty('GateWorld', (ox, 0, 0), col=col)
    m_asph = make_mat('GateAsphalt', '#475569', roughness=0.56)
    m_walk = make_mat('Sidewalk', '#E2E8F0', roughness=0.48)
    m_curb = make_mat('SidewalkCurb', '#CBD5E1', roughness=0.52)
    m_brick = make_mat('GateBrick', '#C2410C', roughness=0.62)
    m_cream = make_mat('ShopCream', '#FEF3C7', roughness=0.50)
    m_pink = make_mat('ShopPink', '#FDA4AF', roughness=0.45)
    m_teal = make_mat('ShopTeal', '#99F6E4', roughness=0.45)
    m_white = make_mat('GateWhite', '#F8FAFC', roughness=0.42)
    m_win_w = make_mat('ShopWarmWin', '#FEF9C3', roughness=0.10, emission='#FDE68A', emission_strength=2.2)
    m_mint = make_mat('ScooterMint', '#2DD4BF', roughness=0.24, coat=0.65)
    m_sc_y = make_mat('ScooterYel', '#FACC15', roughness=0.24, coat=0.65)
    m_sc_p = make_mat('ScooterPeach', '#FB7185', roughness=0.24, coat=0.65)
    m_tire = make_mat('TireBlack', '#0F172A', roughness=0.72)
    m_seat = make_mat('ScooterSeat', '#1E293B', roughness=0.55)
    m_steel = make_mat('GateSteel', '#64748B', roughness=0.28, metallic=0.75)
    m_headl = make_mat('ScooterHeadlight', '#FEF08A', roughness=0.1, emission='#FEF08A', emission_strength=4.5)
    m_red = make_mat('BatRedGlow', '#EF4444', roughness=0.1, emission='#EF4444', emission_strength=5.0)
    m_grn = make_mat('BatGreenGlow', '#22C55E', roughness=0.1, emission='#22C55E', emission_strength=6.5)
    m_tree_t = make_mat('GTreeT', '#92400E', roughness=0.75)
    m_tree_l1 = make_mat('GTreeL1', '#16A34A', roughness=0.62)
    m_tree_l2 = make_mat('GTreeL2', '#4ADE80', roughness=0.60)
    m_sky = make_mat('GateCloud', '#FFFFFF', roughness=0.85, emission='#F8FAFC', emission_strength=0.45)

    # Road, zebra crosswalk, dashed yellow center line & raised sidewalks with bollards!
    make_rbox('GateRoad', (8.0, 36.0, 0.20), bevel=0.01, loc=(0, -8.0, -0.10), mat=m_asph, parent=root, col=col)
    make_rbox('GateWalkL', (5.5, 36.0, 0.30), bevel=0.02, loc=(-6.75, -8.0, -0.02), mat=m_walk, parent=root, col=col)
    make_rbox('GateWalkR', (4.5, 36.0, 0.30), bevel=0.02, loc=(6.25, -8.0, -0.02), mat=m_walk, parent=root, col=col)
    make_rbox('GateCurbL', (0.24, 36.0, 0.16), bevel=0.02, loc=(-4.05, -8.0, 0.08), mat=m_curb, parent=root, col=col)
    for yd in range(7):
        make_rbox(f'GateDash_{yd}', (0.14, 2.0, 0.012), bevel=0.002, loc=(0, 3.0 - yd * 4.5, 0.008), mat=m_headl, parent=root, col=col)
    for zi in range(4):
        make_rbox(f'GateZebra_{zi}', (0.72, 1.85, 0.012), bevel=0.002, loc=(-2.4 + zi * 1.6, -2.6, 0.008), mat=m_white, parent=root, col=col)
    # Yellow/black campus roadside safety bollards + street lamps along left sidewalk (visible in camera!)
    for bi, by in enumerate([-1.5, -4.5, -7.5, -10.5]):
        make_cylinder(f'Bollard_{bi}', 0.075, 0.075, 0.72, loc=(-4.25, by, 0.46), mat=m_sc_y, parent=root, col=col)
    for li, ly in enumerate([-0.5, -7.8]):
        make_cylinder(f'StLampPole_{li}', 0.065, 0.085, 4.4, loc=(-4.45, ly, 2.2), mat=m_steel, parent=root, col=col)
        make_rbox(f'StLampArm_{li}', (0.85, 0.07, 0.07), bevel=0.015, loc=(-4.05, ly, 4.25), mat=m_steel, parent=root, col=col)
        lb = make_sphere(f'StLampBulb_{li}', 0.17, loc=(-3.65, ly, 4.12), mat=m_headl, parent=root, col=col)
        lb.visible_shadow = False

    # Green Campus E-Scooter Charging Pile (`充电桩`) right beside the sidewalk at (-4.6, -6.2)!
    make_rbox('ChgPileBody', (0.42, 0.65, 1.48), bevel=0.04, loc=(-4.65, -6.2, 0.84), mat=m_grn, parent=root, col=col)
    make_rbox('ChgPileScr', (0.05, 0.42, 0.42), bevel=0.01, loc=(-4.42, -6.2, 1.15), mat=m_win_w, parent=root, col=col)

    # ===== VISIBLE UNIVERSITY GATE STREET SHOPS & BRICK CAMPUS WALL (-X = -8.6 .. -11.5, Y = +3 .. -12)! =====
    # 1. Cute Milk Tea Shop (`校门口奶茶铺`) at (-9.2, -2.5) with pink/white striped awning & glowing window!
    sh1 = make_empty('MilkTeaShop', (-9.2, -2.5, 0.0), parent=root, col=col)
    make_rbox('Sh1Body', (4.4, 5.6, 4.6), bevel=0.10, loc=(0, 0, 2.3), mat=m_cream, parent=sh1, col=col)
    make_rbox('Sh1Roof', (4.8, 6.0, 0.52), bevel=0.08, loc=(0, 0, 4.75), mat=m_pink, parent=sh1, col=col)
    w1 = make_rbox('Sh1Win', (0.12, 3.6, 1.65), bevel=0.02, loc=(2.20, 0, 1.45), mat=m_win_w, parent=sh1, col=col)
    w1.visible_shadow = False
    for ai in range(6):
        make_rbox(f'Sh1Awn_{ai}', (0.95, 0.72, 0.14), bevel=0.02, loc=(2.58, -1.80 + ai * 0.72, 2.52), rot=(0, math.radians(22.0), 0), mat=m_pink if ai % 2 == 0 else m_white, parent=sh1, col=col)
    mt_p = TEX_DIR / 'sign_milktea.png'
    if mt_p.exists():
        m_mt = _make_emissive_img_mat('SignMilkTeaMat', mt_p, emission_strength=0.65, roughness=0.30)
        make_rbox('Sh1SignBox', (0.18, 3.6, 1.18), bevel=0.03, loc=(2.24, 0, 3.62), mat=m_white, parent=sh1, col=col)
        sp1 = _make_uv_plane('Sh1SignFace', 3.45, 1.08, loc=(2.35, 0, 3.62), rot=(math.pi / 2, 0, math.pi / 2), mat=m_mt, parent=sh1, col=col)
        sp1.visible_shadow = False

    # 2. Cute 24H Campus Convenience Store (`24H 校园便利店`) at (-9.2, -8.8) with teal awning & glowing vending machine!
    sh2 = make_empty('Store24H', (-9.2, -8.8, 0.0), parent=root, col=col)
    make_rbox('Sh2Body', (4.4, 5.8, 4.9), bevel=0.10, loc=(0, 0, 2.45), mat=m_white, parent=sh2, col=col)
    make_rbox('Sh2Roof', (4.8, 6.2, 0.55), bevel=0.08, loc=(0, 0, 5.05), mat=m_teal, parent=sh2, col=col)
    w2 = make_rbox('Sh2Win', (0.12, 3.8, 1.75), bevel=0.02, loc=(2.20, 0, 1.48), mat=m_win_w, parent=sh2, col=col)
    w2.visible_shadow = False
    for ai in range(6):
        make_rbox(f'Sh2Awn_{ai}', (0.95, 0.72, 0.14), bevel=0.02, loc=(2.58, -1.80 + ai * 0.72, 2.55), rot=(0, math.radians(22.0), 0), mat=m_teal if ai % 2 == 0 else m_white, parent=sh2, col=col)
    st_p = TEX_DIR / 'sign_store.png'
    if st_p.exists():
        m_st = _make_emissive_img_mat('SignStoreMat', st_p, emission_strength=0.65, roughness=0.30)
        make_rbox('Sh2SignBox', (0.18, 3.6, 1.18), bevel=0.03, loc=(2.24, 0, 3.72), mat=m_white, parent=sh2, col=col)
        sp2 = _make_uv_plane('Sh2SignFace', 3.45, 1.08, loc=(2.35, 0, 3.72), rot=(math.pi / 2, 0, math.pi / 2), mat=m_st, parent=sh2, col=col)
        sp2.visible_shadow = False
    # Glowing Red Vending Machine on sidewalk outside store!
    make_rbox('VendMachine', (0.68, 0.92, 1.75), bevel=0.05, loc=(-6.5, -10.8, 0.98), mat=m_red, parent=root, col=col)
    vw = make_rbox('VendGlass', (0.06, 0.72, 1.05), bevel=0.01, loc=(-6.15, -10.8, 1.18), mat=m_win_w, parent=root, col=col)
    vw.visible_shadow = False

    # 3. Warm Brick University Gate Arch visible across street at Y = +2.6!
    for sx in (-1, 1):
        make_rbox(f'GatePillar_{sx}', (0.95, 0.95, 4.6), bevel=0.04, loc=(sx * 4.2, 2.6, 2.3), mat=m_brick, parent=root, col=col)
    make_rbox('GateBeam', (9.8, 0.75, 0.92), bevel=0.04, loc=(0, 2.6, 4.55), mat=m_brick, parent=root, col=col)
    make_rbox('GatePlaque', (4.2, 0.80, 0.56), bevel=0.03, loc=(0, 2.6, 4.55), mat=m_cream, parent=root, col=col)

    # 4. Lush Multi-Puff 2-Tone Green Trees + Fluffy Visible Sky Clouds!
    for ti, (tx, ty, sc) in enumerate([(-5.3, 0.6, 1.05), (-5.5, -5.2, 0.95), (-5.4, -12.6, 1.10), (5.2, -3.0, 1.0), (5.2, -10.0, 1.05)]):
        make_cylinder(f'GT_{ti}', 0.18 * sc, 0.24 * sc, 1.75 * sc, loc=(tx, ty, 0.95 * sc), mat=m_tree_t, parent=root, col=col)
        make_sphere(f'GLA_{ti}', 0.96 * sc, segments=28, rings=18, loc=(tx, ty, 2.40 * sc), mat=m_tree_l1, parent=root, col=col)
        make_sphere(f'GLB_{ti}', 0.72 * sc, segments=24, rings=16, loc=(tx + 0.55 * sc, ty - 0.30 * sc, 2.15 * sc), mat=m_tree_l2, parent=root, col=col)
        make_sphere(f'GLC_{ti}', 0.68 * sc, segments=24, rings=16, loc=(tx - 0.45 * sc, ty + 0.35 * sc, 2.18 * sc), mat=m_tree_l2, parent=root, col=col)
    for ci, (cx, cy, cz, sc) in enumerate([(-8, 10, 8.2, 1.4), (-1, 13, 9.6, 1.6), (-13, 2, 8.8, 1.3)]):
        for dx, dz, r in [(0, 0, 1.2), (-1.1, -0.2, 0.9), (1.1, -0.2, 0.95)]:
            c = make_sphere(f'GCloud_{ci}_{dx}', r * sc, segments=26, rings=16, loc=(cx + dx * sc, cy, cz + dz * sc), mat=m_sky, parent=root, col=col)
            c.visible_shadow = False

    # 5. Helper to build Cute Q-Version Scooters + 2 Extra Parked Pastel Scooters on Sidewalk!
    def build_mini_scooter(nm, loc_p, rot_z_deg, body_mat):
        s_root = make_empty(nm, loc_p, rot=(0, 0, math.radians(rot_z_deg)), parent=root, col=col)
        make_cylinder(f'{nm}_WF', 0.24, 0.24, 0.14, loc=(0, -0.58, 0.24), rot=(0, math.pi / 2, 0), mat=m_tire, parent=s_root, col=col)
        make_cylinder(f'{nm}_WB', 0.24, 0.24, 0.14, loc=(0, 0.56, 0.24), rot=(0, math.pi / 2, 0), mat=m_tire, parent=s_root, col=col)
        make_rbox(f'{nm}_Deck', (0.44, 1.05, 0.14), bevel=0.04, loc=(0, 0.0, 0.30), mat=body_mat, parent=s_root, col=col)
        make_rbox(f'{nm}_Rear', (0.48, 0.68, 0.42), bevel=0.10, loc=(0, 0.36, 0.54), mat=body_mat, parent=s_root, col=col)
        make_rbox(f'{nm}_Seat', (0.40, 0.58, 0.14), bevel=0.05, loc=(0, 0.32, 0.78), mat=m_seat, parent=s_root, col=col)
        make_rbox(f'{nm}_Shield', (0.46, 0.22, 0.78), bevel=0.07, loc=(0, -0.50, 0.68), rot=(-0.18, 0, 0), mat=body_mat, parent=s_root, col=col)
        make_cylinder(f'{nm}_Handle', 0.025, 0.025, 0.68, loc=(0, -0.44, 1.06), rot=(0, math.pi / 2, 0), mat=m_seat, parent=s_root, col=col)
        make_sphere(f'{nm}_Lamp', 0.09, loc=(0, -0.62, 0.88), mat=m_headl, parent=s_root, col=col)
        return s_root

    build_mini_scooter('ParkedScooterYel',   (-5.3, -3.8, 0.13), 68.0, m_sc_y)
    build_mini_scooter('ParkedScooterPeach', (-5.3, -8.4, 0.13), 75.0, m_sc_p)

    # HERO Q-Version Pastel Mint E-Scooter (`scooter_root`)!
    sc = build_mini_scooter('HeroScooter', (-1.05, -6.5, 0.0), 0.0, m_mint)
    # Floating 3D Crisp Textured Red 0% vs Green 100% Supercharge Card above scooter (angled toward camera)!
    bat_red = make_empty('ScootBatRed', (0.0, -0.15, 1.56), rot=(0, 0, math.radians(-26.0)), parent=sc, col=col)
    bat_grn = make_empty('ScootBatGrn', (0.0, -0.15, 1.56), rot=(0, 0, math.radians(-26.0)), parent=sc, col=col)
    b0_p, b100_p = TEX_DIR / 'scooter_bat_0.png', TEX_DIR / 'scooter_bat_100.png'
    for grp, pth, rim_m, nm in [(bat_red, b0_p, m_red, 'Red'), (bat_grn, b100_p, m_grn, 'Grn')]:
        bk = make_rbox(f'BatBack_{nm}', (0.76, 0.05, 0.39), bevel=0.02, loc=(0, 0.02, 0), mat=rim_m, parent=grp, col=col)
        bk.visible_shadow = False
        if pth.exists():
            mb = _make_emissive_img_mat(f'ScootBatMat_{nm}', pth, emission_strength=1.4, roughness=0.22)
            pl = _make_uv_plane(f'BatFace_{nm}', 0.72, 0.36, loc=(0, -0.012, 0), rot=(math.pi / 2, 0, 0), mat=mb, parent=grp, col=col)
            pl.visible_shadow = False
    chg_ring = make_torus_arc('ScootChgRing', 0.95, 0.045, 0, math.pi * 2, major_seg=36, loc=(0, 0, 0.55), mat=m_grn, parent=sc, col=col)
    chg_ring.visible_shadow = False

    lk = add_light('GateSun', 'AREA', energy=1600.0, color='#FFF6E0', loc=(ox + 6.0, -3.0, 11.5), size=7.0, col=col)
    aim_object_at(lk, (ox - 2.0, -6.5, 0.8))
    lf = add_light('GateFill', 'AREA', energy=540.0, color='#BAE6FD', loc=(ox - 6.0, -10.0, 7.5), size=8.0, col=col)
    lf.data.use_shadow = False
    aim_object_at(lf, (ox - 2.0, -6.5, 0.8))
    return {'root': root, 'scooter': sc, 'bat_red': bat_red, 'bat_grn': bat_grn, 'chg_ring': chg_ring}


def build_city_pebble_world(col, ox=140.0):
    """Stylized Sunny City Avenue with shaking traffic lights, Q-cars, TINY HERO PEBBLE, and expanding TV-static nuke sphere!"""
    root = make_empty('CityWorld', (ox, 0, 0), col=col)
    m_road = make_mat('CityRoad', '#475569', roughness=0.55)
    m_walk = make_mat('CityWalk', '#E2E8F0', roughness=0.48)
    m_white = make_mat('CityWhite', '#F8FAFC', roughness=0.45)
    m_yel = make_mat('CityYellow', '#FACC15', roughness=0.42)
    m_pole = make_mat('LampPole', '#64748B', roughness=0.25, metallic=0.72)
    m_red = make_mat('TLRed', '#EF4444', roughness=0.1, emission='#EF4444', emission_strength=8.0)
    m_amb = make_mat('TLYel', '#FACC15', roughness=0.1, emission='#FACC15', emission_strength=6.5)
    m_grn = make_mat('TLGrn', '#22C55E', roughness=0.1, emission='#22C55E', emission_strength=8.0)
    m_win = make_mat('CityBldWin', '#E0F2FE', roughness=0.12, coat=0.85, emission='#BAE6FD', emission_strength=0.45)
    m_blds = [
        make_mat('BldSky', '#BAE6FD', roughness=0.45),
        make_mat('BldPeach', '#FED7AA', roughness=0.45),
        make_mat('BldMint', '#A7F3D0', roughness=0.45),
        make_mat('BldLav', '#DDD6FE', roughness=0.45),
    ]
    m_car_r = make_mat('CarRed', '#F43F5E', roughness=0.22, coat=0.75)
    m_car_b = make_mat('CarBlue', '#3B82F6', roughness=0.22, coat=0.75)
    m_tire = make_mat('CityTire', '#0F172A', roughness=0.72)
    m_pebble = make_mat('HeroPebbleMat', '#94A3B8', roughness=0.75)
    m_peb_ring = make_mat('PebbleAlertRing', '#EF4444', roughness=0.1, emission='#EF4444', emission_strength=5.5)

    make_rbox('CityAsphalt', (10.5, 42.0, 0.20), bevel=0.01, loc=(0, -10.0, -0.10), mat=m_road, parent=root, col=col)
    for sx in (-1, 1):
        make_rbox(f'CitySidewalk_{sx}', (4.5, 42.0, 0.32), bevel=0.02, loc=(sx * 7.4, -10.0, -0.02), mat=m_walk, parent=root, col=col)
    # Zebra crosswalk & lane dashes
    for zi in range(5):
        make_rbox(f'Zebra_{zi}', (0.75, 2.2, 0.012), bevel=0.002, loc=(-3.2 + zi * 1.6, -12.0, 0.008), mat=m_white, parent=root, col=col)
    for di in range(7):
        make_rbox(f'CDash_{di}', (0.14, 2.1, 0.012), bevel=0.002, loc=(0, 3.0 - di * 4.5, 0.008), mat=m_yel, parent=root, col=col)

    # Pastel stylized buildings with crisp glowing window strips + overhead TV-static billboard!
    for bi, by in enumerate([2.0, -5.5, -13.0, -20.5, -27.5]):
        for sx in (-1, 1):
            bh = 7.5 + ((bi * 3 + (1 if sx > 0 else 0)) % 4) * 2.2
            make_rbox(f'CityBld_{sx}_{bi}', (4.2, 6.2, bh), bevel=0.12, loc=(sx * 8.6, by, bh * 0.5), mat=m_blds[(bi + (0 if sx > 0 else 2)) % 4], parent=root, col=col)
            # Clean horizontal glass window bands facing the street!
            for wz in (2.2, 4.0, 5.8):
                if wz + 0.6 < bh:
                    make_rbox(f'BldWin_{sx}_{bi}_{wz}', (0.10, 4.8, 0.72), bevel=0.02, loc=(sx * 6.48, by, wz), mat=m_win, parent=root, col=col)

    bb_p = TEX_DIR / 'city_billboard.png'
    if bb_p.exists():
        # Sleek overhead avenue gantry with '全城信号已被接管' glowing screen facing camera (-Y)!
        make_rbox('GantryBeam', (11.2, 0.35, 0.35), bevel=0.04, loc=(0.0, -2.2, 5.4), mat=m_pole, parent=root, col=col)
        for sx in (-5.4, 5.4):
            make_cylinder(f'GantryLeg_{sx}', 0.16, 0.20, 5.5, loc=(sx, -2.2, 2.75), mat=m_pole, parent=root, col=col)
        make_rbox('BillboardBack', (4.4, 0.22, 2.2), bevel=0.06, loc=(0.0, -2.2, 6.65), mat=m_tire, parent=root, col=col)
        m_bb = _make_emissive_img_mat('CityBillboardMat', bb_p, emission_strength=1.55, roughness=0.18)
        bp = _make_uv_plane('BillboardFace', 4.16, 2.04, loc=(0.0, -2.33, 6.65), rot=(math.pi / 2, 0, 0), mat=m_bb, parent=root, col=col)
        bp.visible_shadow = False

    # Shaking Traffic Lights (bulbs at y=-0.13 facing camera!) & Parked Stylized Cars (animated dynamically in S09!)
    shakers = []
    for ti, (sx, ty) in enumerate([(-4.6, -5.5), (4.6, -10.5), (-4.6, -16.0)]):
        tl = make_empty(f'TrafficLight_{ti}', (sx, ty, 0.0), parent=root, col=col)
        make_cylinder(f'TLPole_{ti}', 0.09, 0.11, 4.2, loc=(0, 0, 2.1), mat=m_pole, parent=tl, col=col)
        make_rbox(f'TLArm_{ti}', (1.6, 0.10, 0.10), bevel=0.02, loc=(-sx * 0.16, 0, 4.05), mat=m_pole, parent=tl, col=col)
        make_rbox(f'TLBox_{ti}', (0.36, 0.24, 0.92), bevel=0.04, loc=(-sx * 0.28, 0, 3.85), mat=m_tire, parent=tl, col=col)
        make_sphere(f'TLRedL_{ti}', 0.105, loc=(-sx * 0.28, -0.13, 4.13), mat=m_red, parent=tl, col=col)
        make_sphere(f'TLYelL_{ti}', 0.105, loc=(-sx * 0.28, -0.13, 3.85), mat=m_amb, parent=tl, col=col)
        make_sphere(f'TLGrnL_{ti}', 0.105, loc=(-sx * 0.28, -0.13, 3.57), mat=m_grn, parent=tl, col=col)
        shakers.append(tl)

    for ci, (cx, cy, cmat) in enumerate([(-2.8, -7.2, m_car_r), (2.9, -13.5, m_car_b)]):
        car = make_empty(f'CityCar_{ci}', (cx, cy, 0.0), parent=root, col=col)
        make_rbox(f'CarBody_{ci}', (1.55, 2.85, 0.68), bevel=0.14, loc=(0, 0, 0.56), mat=cmat, parent=car, col=col)
        make_rbox(f'CarCab_{ci}', (1.32, 1.48, 0.58), bevel=0.14, loc=(0, 0.15, 1.12), mat=m_white, parent=car, col=col)
        for wx in (-0.78, 0.78):
            for wy in (-0.88, 0.88):
                make_cylinder(f'CW_{ci}_{wx}_{wy}', 0.28, 0.28, 0.18, loc=(wx, wy, 0.28), rot=(0, math.pi / 2, 0), mat=m_tire, parent=car, col=col)
        shakers.append(car)

    # THE TINY HERO PEBBLE sitting alone on the road at (0.0, -14.8, 0.028) + dramatic red highlight ring (shown only in S10!)
    pebble = make_sphere('HeroPebble', 0.048, scale=(1.35, 0.95, 0.68), segments=28, rings=18, loc=(0.0, -14.8, 0.028), rot=(0.2, 0.4, 0.6), mat=m_pebble, parent=root, col=col)
    peb_ring = make_torus_arc('PebbleRing', 0.12, 0.010, 0, math.pi * 2, major_seg=32, loc=(0.0, -14.8, 0.012), mat=m_peb_ring, parent=root, col=col)
    peb_ring.visible_shadow = False

    # Expanding Cyber Cyan Nuclear Shockwave Dome + Twin Rocket Plasma Plumes (hidden until f=1259!)
    m_nuke = make_mat('NukeCyanDome', '#38BDF8', roughness=0.08, emission='#38BDF8', emission_strength=6.5, alpha=0.45)
    nuke_dome = make_sphere('NukeShockDome', 1.0, segments=40, rings=26, loc=(0.0, -14.8, 0.2), mat=m_nuke, parent=root, col=col)
    nuke_dome.visible_shadow = False

    m_jet = make_mat('RocketPlasmaJet', '#7DD3FC', roughness=0.1, emission='#38BDF8', emission_strength=9.5, alpha=0.72)
    rocket_jets = make_empty('RocketJets', (0, 0, 0), parent=root, col=col)
    for sx in (-0.15, 0.15):
        jc = make_cylinder(f'JetCone_{sx}', 0.28, 0.08, 3.2, segments=24, loc=(sx, 0, -1.6), mat=m_jet, parent=rocket_jets, col=col)
        jc.visible_shadow = False

    # High-altitude fluffy smooth clouds at Z=12..36 for S11 Stratosphere Rocket Ascent!
    m_cld = make_mat('StratCloud', '#FFFFFF', roughness=0.82, emission='#F0F9FF', emission_strength=0.45)
    for cz in (12.0, 20.0, 28.0, 36.0):
        for sx, dy in [(-3.2, -1.5), (3.4, 1.2), (-2.2, 2.5), (2.6, -2.2)]:
            cl = make_sphere(f'SkyCld_{cz}_{sx}', 1.8, scale=(1.5, 1.2, 0.72), segments=36, rings=24, loc=(sx, -14.8 + dy, cz), mat=m_cld, parent=root, col=col)
            cl.visible_shadow = False

    lk = add_light('CitySun', 'AREA', energy=1950.0, color='#FFF6E0', loc=(ox - 8.0, -4.0, 16.0), size=8.0, col=col)
    aim_object_at(lk, (ox, -12.0, 0.5))
    lf = add_light('CitySkyFill', 'AREA', energy=720.0, color='#BAE6FD', loc=(ox + 8.0, -16.0, 12.0), size=10.0, col=col)
    lf.data.use_shadow = False
    aim_object_at(lf, (ox, -12.0, 0.5))

    return {
        'root': root, 'shakers': shakers, 'pebble': pebble, 'peb_ring': peb_ring,
        'nuke_dome': nuke_dome, 'rocket_jets': rocket_jets,
    }


def build_scene_b(aspect='9x16', samples=16):
    clear_scene()
    scene = bpy.context.scene
    res_x, res_y = (1080, 1920) if aspect == '9x16' else (1920, 1080)
    configure_eevee_studio(
        scene, res_x=res_x, res_y=res_y, fps=30, samples=samples,
        motion_blur=True, shutter=0.14, bloom_strength=0.20, bloom_threshold=1.18, raytracing=True,
    )
    scene.frame_start = 632
    scene.frame_end = 1449
    scene.view_settings.exposure = 0.04
    set_world_bg(scene, color='#60A5FA', strength=0.72)  # Bright cheerful sunny sky blue!

    col_env = ensure_collection('WorldEnv')
    col_char = ensure_collection('Characters')
    col_fx = ensure_collection('Effects')

    build_stairwell_world(col_env, ox=0.0)
    build_campus_track_world(col_env, ox=45.0)
    gate = build_scooter_gate_world(col_env, ox=90.0)
    city = build_city_pebble_world(col_env, ox=140.0)

    xj = create_xiaojiu_v3('Xiaojiu', col=col_char)
    phone = create_hero_phone_v2('HeroPhone', col=col_char)
    runner = create_stylized_npc('Runner', hoodie_hex='#F97316', pants_hex='#0F172A', hair_hex='#1E293B', shoe_hex='#38BDF8', headband_hex='#FFFFFF', col=col_char)
    # 3 Additional Expressive Campus Stadium Spectators & Joggers watching Xiaojiu blast past in disbelief!
    spec1 = create_stylized_npc('SpecYellow', hoodie_hex='#EAB308', pants_hex='#1E3A8A', hair_hex='#3F2212', shoe_hex='#F8FAFC', col=col_char)
    spec2 = create_stylized_npc('SpecPink',   hoodie_hex='#FB7185', pants_hex='#334155', hair_hex='#0F172A', shoe_hex='#F43F5E', headband_hex='#FEF08A', col=col_char)
    spec3 = create_stylized_npc('SpecMint',   hoodie_hex='#14B8A6', pants_hex='#1E293B', hair_hex='#451A03', shoe_hex='#FACC15', col=col_char)
    # S08 Campus Gate NPCs: Stunned E-Scooter Owner + Amazed Sidewalk Bystander!
    sc_owner = create_stylized_npc('ScooterOwner', hoodie_hex='#3B82F6', pants_hex='#1E293B', hair_hex='#111827', shoe_hex='#FACC15', headband_hex='#EF4444', col=col_char)
    gate_passer = create_stylized_npc('GatePasser', hoodie_hex='#A855F7', pants_hex='#334155', hair_hex='#3F2212', shoe_hex='#F8FAFC', col=col_char)
    soul = create_xiaojiu_soul('XiaojiuSoul', col=col_fx)

    cam = make_camera('SceneBCam', lens=26.0, fstop=3.5, dof=False, col=col_env)
    cam.data.sensor_fit = 'VERTICAL'
    cam.data.sensor_height = 36.0
    scene.camera = cam

    zap_l = add_light('SceneBZapLight', 'POINT', energy=50.0, color='#38BDF8', loc=(0, 0, 1.0), size=0.25, col=col_fx)
    zap_l.data.use_shadow = False

    # Twin glowing cyan Maglev Plasma Hover Rings underneath Xiaojiu's floating sneakers in S07..S09!
    m_mag_in = make_mat('MaglevRingIn', '#7DD3FC', roughness=0.08, emission='#38BDF8', emission_strength=9.5, alpha=0.82)
    m_mag_out = make_mat('MaglevRingOut', '#38BDF8', roughness=0.10, emission='#0EA5E9', emission_strength=6.5, alpha=0.55)
    mag_halo = make_empty('MaglevHoverHalo', (45.0, 0, 0.05), col=col_fx)
    mr1 = make_torus_arc('MaglevInner', 0.34, 0.026, 0, math.pi * 2, major_seg=32, loc=(0, 0, 0.04), mat=m_mag_in, parent=mag_halo, col=col_fx)
    mr2 = make_torus_arc('MaglevOuter', 0.56, 0.018, 0, math.pi * 2, major_seg=36, loc=(0, 0, 0.01), mat=m_mag_out, parent=mag_halo, col=col_fx)
    mr1.visible_shadow = False
    mr2.visible_shadow = False
    set_vis_tree(mag_halo, False, 632)

    def key_phone_world(f, loc, rot_deg):
        key_transform(phone['root'], f, loc=loc, rot=tuple(math.radians(a) for a in rot_deg))

    def key_zap(f, loc, energy):
        zap_l.location = Vector(loc)
        zap_l.keyframe_insert('location', frame=f)
        zap_l.data.energy = energy
        zap_l.data.keyframe_insert('energy', frame=f)

    # Initial visibilities
    set_leg_mode(xj, 'rigid', 632)
    set_elec_arcs_vis(xj, True, 632)
    set_phone_screen(phone, 's5', 632)
    set_vis_tree(runner['root'], False, 632)
    for sp in (spec1, spec2, spec3, sc_owner, gate_passer):
        set_vis_tree(sp['root'], False, 632)
    set_vis_tree(soul, False, 632)
    set_vis_tree(city['nuke_dome'], False, 632)
    set_vis_tree(city['rocket_jets'], False, 632)
    set_vis_tree(city['peb_ring'], False, 632)
    set_vis_tree(gate['bat_red'], True, 632)
    set_vis_tree(gate['bat_grn'], False, 632)
    set_vis_tree(gate['chg_ring'], False, 632)

    # =========================================================================
    # S06 (f=632..793, X=0): SEAMLESS CRAWL-IN FROM SCENE A -> ZERO-CLIP STAIR TUMBLE -> NOSE-SWIPES x3!
    # =========================================================================
    # Start framed on 4F top landing (Y=+2.0, Z=2.4) showing painful crawl-in right under '4F 楼梯间' sign, then track down stairs!
    set_cam_key(cam, 632, loc=(1.18, -1.45, 3.25), look_at=(0.0, 2.05, 2.55), lens=24.0)
    set_cam_key(cam, 654, loc=(1.18, -1.85, 3.05), look_at=(0.0, 1.55, 2.40), lens=24.0)
    set_cam_key(cam, 690, loc=(1.24, -3.95, 2.15), look_at=(0.0, -0.75, 1.55), lens=24.0)
    set_cam_key(cam, 725, loc=(1.24, -5.65, 1.25), look_at=(0.0, -2.95, 0.65), lens=24.0)
    # Cut to lobby floor shot at f=726 showing sprawled Xiaojiu & intact glowing 1% phone sliding forward!
    set_cam_key(cam, 726, loc=(-1.10, -7.25, 0.62), look_at=(-0.05, -5.05, 0.34), lens=26.0)
    set_cam_key(cam, 793, loc=(-0.95, -7.45, 0.54), look_at=(-0.08, -5.45, 0.26), lens=27.0)
    make_cam_step_cut(cam, 726)

    # Seamless suffering crawl face from Scene A -> panicked gasp tipping over edge -> screaming tumble -> lobby splat!
    set_face_v3(xj, 632, mouth='grit_teeth', mouth_scale=(1.32, 1.0, 1.24), squeeze_eyes=True, brow_L=(-0.012, -0.34), brow_R=(-0.012, 0.34), sweat=2, blush_scale=1.45)
    set_face_v3(xj, 650, mouth='uhoh_o', mouth_scale=(1.18, 1.0, 1.22), squeeze_eyes=False, eye_scale=1.32, eye_squint_z=1.18, pupil_scale=0.42, brow_L=(0.04, 0.26), brow_R=(0.04, -0.26), sweat=2)
    set_face_v3(xj, 656, mouth='scream_huge', mouth_scale=(1.28, 1.0, 1.32), eye_scale=1.32, eye_squint_z=1.20, pupil_scale=0.40, brow_L=(0.044, 0.28), brow_R=(0.044, -0.28), sweat=2)
    set_face_v3(xj, 726, mouth='uhoh_o', squeeze_eyes=True, brow_L=(-0.01, -0.26), brow_R=(-0.01, 0.26), sweat=2)
    set_face_v3(xj, 760, mouth='grit_teeth', squeeze_eyes=False, eye_scale=1.15, eye_squint_z=0.95, pupil_scale=0.72, gaze=(0.0, -0.018), brow_L=(0.02, 0.16), brow_R=(0.02, -0.16), sweat=2)

    def stair_surface_z(y):
        """Exact upper convex envelope of TopLand (Y>=1.50 -> Z=2.40), 12 steps (Y=-3.32..1.50), and LobbyFloor (Y<=-3.32 -> Z=0)."""
        if y >= 1.50:
            return 2.40
        if y <= -3.32:
            return 0.0
        return 2.40 * (y + 3.32) / 4.82 + 0.08

    for f in range(632, 794):
        if f <= 653:
            # Beat 1 (f=632..653): Exact painful army-crawl continuation from Scene A across 4F Top Landing (Z=2.40)!
            cu = (f - 632) / 21.0
            crawl_ph = (f - 632) * 0.34
            stroke = math.sin(crawl_ph)
            lift = abs(math.cos(crawl_ph))
            buzz = math.sin(f * 4.2)
            ry = 2.65 - 0.85 * cu  # Crawls right up to the yellow edge strip (Y=1.50)!
            rx = 0.04 * stroke
            yaw = 7.0 * stroke
            # Phone slides off the top step edge on f=649..653 -> Xiaojiu lunges forward in panic!
            tip = max(0.0, (f - 647) / 6.0)
            key_transform(xj['root'], f, loc=(rx, ry, 2.40), rot=(math.radians(18.0 * tip), 0, math.radians(yaw)))
            apply_body_pose_v3(xj, {
                'pelvis_loc': (0.0, 0.0, 0.245 + 0.024 * lift),
                'pelvis': (82.0, 8.0 * stroke, -6.0 * stroke),
                'torso': (8.0 + 4.0 * lift, 6.0 * stroke, -9.0 * stroke),
                'chest': (-8.0, 3.0 * stroke, -6.0 * stroke),
                'neck': (-26.0, 0.0, 4.0 * stroke),
                'head': (-34.0 + 6.0 * lift, 5.0 * stroke, 0.0),
                'shoulder_L': (-102.0 - 34.0 * stroke - 18.0 * tip, 26.0 + 16.0 * stroke, 0),
                'elbow_L': (-46.0 + 30.0 * stroke, 0, -14.0), 'hand_L': (-40.0, 0, 0),
                'shoulder_R': (-102.0 + 34.0 * stroke - 26.0 * tip, -26.0 + 16.0 * stroke, 0),
                'elbow_R': (-46.0 - 30.0 * stroke, 0, 14.0), 'hand_R': (-40.0, 0, 0),
                'hip_L': (5.0 + 4.5 * buzz, -9.0, 0), 'knee_L': (6.0 + 3.5 * buzz, 0, 0), 'foot_L': (28.0, 0, 0),
                'hip_R': (5.0 - 4.5 * buzz, 9.0, 0),  'knee_R': (6.0 - 3.5 * buzz, 0, 0), 'foot_R': (28.0, 0, 0),
            }, f)
            py_p = ry - 0.88 - 0.35 * tip
            pz_p = max(stair_surface_z(py_p) + 0.014, 2.412 - 0.25 * tip * tip)
            key_phone_world(f, (rx - 0.08, py_p, pz_p), (90.0 + 35.0 * tip, 12.0 * tip, 168.0))
            key_zap(f, (rx, ry + 0.3, 2.65), 65.0)
        elif f <= 725:
            # Beat 2 (f=654..725): ZERO-CLIPPING Compact Tucked Bounce Tumble Down All 12 Steps!
            # Center of mass sits AT root (`pelvis_loc=(0,0,0)`) so max body radius = 0.56m; root Z stays strictly >= stair_surface_z(ry) + 0.68m!
            u = (f - 654) / 71.0
            tuck = min(1.0, (f - 654) / 6.0)
            untuck = max(0.0, (f - 719) / 6.0)  # smoothly flattens onto LobbyFloor right before f=726!
            ry = 1.80 - 5.75 * u  # +1.80 -> -3.95 (well past Step 11 front at Y=-3.32!)
            surf_z = stair_surface_z(ry)
            bounce = 0.34 * abs(math.sin(u * 4.0 * math.pi)) * (1.0 - untuck)
            clearance = (0.22 * (1.0 - tuck) + 0.78 * tuck) * (1.0 - untuck) + 0.22 * untuck
            rz = surf_z + clearance + bounce
            # Smooth continuous forward roll from +82 deg crawl pitch through 3 full somersaults!
            tumble_x = 82.0 * (1.0 - tuck) + (82.0 + u * 3.0 * 360.0) * tuck
            # On untuck (f=719..725), land cleanly face-down near 84 deg pitch!
            if untuck > 0.0:
                tumble_x = tumble_x * (1.0 - untuck) + (3.0 * 360.0 + 84.0) * untuck
            key_transform(xj['root'], f, loc=(0.06 * math.sin(u * 8.0), ry, rz), rot=(math.radians(tumble_x), math.radians(12.0 * math.sin(u * 10.0) * (1.0 - untuck)), 0))
            apply_body_pose_v3(xj, {
                # Shift pelvis down -0.22 during tumble so CHEST (true visual center of head+tucked legs) sits right at root -> max radius 0.56m!
                'pelvis_loc': (0.0, 0.0, 0.205 * (1.0 - tuck) - 0.22 * tuck * (1.0 - untuck) + 0.22 * untuck),
                'pelvis': (0.0, 0.0, 0.0),
                'torso': (24.0 * tuck * (1.0 - untuck), 0, 0),
                'chest': (14.0 * tuck * (1.0 - untuck), 0, 0),
                'neck': (6.0 * tuck * (1.0 - untuck), 0, 0),
                'head': (14.0 * tuck * (1.0 - untuck), 0, 0),
                'shoulder_L': (-108.0, 26.0, 0), 'elbow_L': (-62.0, 0, 0), 'hand_L': (0, 0, 0),
                'shoulder_R': (-108.0, -26.0, 0), 'elbow_R': (-62.0, 0, 0), 'hand_R': (0, 0, 0),
                # Tucked compact legs (radius < 0.56m -> ZERO clipping into any step!)
                'hip_L': (-44.0 * tuck * (1.0 - untuck), -7.0, 0), 'knee_L': (78.0 * tuck * (1.0 - untuck), 0, 0), 'foot_L': (16.0, 0, 0),
                'hip_R': (-44.0 * tuck * (1.0 - untuck), 7.0, 0),  'knee_R': (78.0 * tuck * (1.0 - untuck), 0, 0), 'foot_R': (16.0, 0, 0),
            }, f)
            # Phone bounces high & clean ABOVE stair envelope, booping right across Xiaojiu's nose on f=658, 682, 706!!
            boop = min(abs(f - 658), abs(f - 682), abs(f - 706))
            p_off = 0.24 if boop <= 4 else 0.54
            py_p = ry - p_off
            pz_p = max(stair_surface_z(py_p) + 0.24, rz + 0.26 + 0.20 * math.cos(f * 0.32))
            key_phone_world(f, (0.16 * math.sin(f * 0.25), py_p, pz_p), (f * 15.0, f * 10.0, 0))
            key_zap(f, (0.0, ry, rz + 0.2), 105.0 if boop <= 4 else 48.0)
        else:
            # Lobby landing sprawl (hands resting cleanly ON TOP of porcelain tiles, ZERO floor clipping!) + glowing phone sliding out!
            du = (f - 726) / 67.0
            se = 1.0 - (1.0 - min(1.0, du * 2.5)) ** 3
            ry = -4.05 - 0.55 * se
            key_transform(xj['root'], f, loc=(0.0, ry, 0.02), rot=(0, 0, 0))
            apply_body_pose_v3(xj, {
                'pelvis_loc': (0, 0, 0.34), 'pelvis': (76.0, 0, 0), 'torso': (4.0, 0, 0), 'chest': (-10.0, 0, 0),
                'neck': (-26.0, 0, 0), 'head': (-32.0, 0, 0),
                # Both arms braced forward-outward cleanly ABOVE glossy floor tiles (100% zero floor penetration!)
                'shoulder_L': (-62.0, 32.0, 0), 'elbow_L': (-34.0, 0, -10.0), 'hand_L': (-42.0, 0, 0),
                'shoulder_R': (-62.0, -32.0, 0), 'elbow_R': (-34.0, 0, 10.0), 'hand_R': (-42.0, 0, 0),
                'hip_L': (6.0, -8.0, 0), 'knee_L': (6.0, 0, 0), 'foot_L': (20.0, 0, 0),
                'hip_R': (6.0, 8.0, 0), 'knee_R': (6.0, 0, 0), 'foot_R': (20.0, 0, 0),
            }, f)
            # Phone bounces once & slides face-UP to (-0.18, -5.85, 0.012)!
            pu = min(1.0, (f - 726) / 28.0)
            pe = 1.0 - (1.0 - pu) ** 2
            pz = 0.012 + (0.18 * math.sin(pu * 3.0 * math.pi) * (1.0 - pu) if pu < 0.55 else 0.0)
            key_phone_world(f, (-0.18, -4.85 - 1.00 * pe, pz), (90.0, 0.0, 168.0))
            key_zap(f, (0.0, ry + 0.4, 0.25), 55.0)

    # =========================================================================
    # S07 (f=794..928, X=45): CAMPUS 400m TRACK — UPRIGHT MAGLEV SURFING 120 km/h PAST RUNNER!
    # =========================================================================
    set_cam_key(cam, 793, loc=(-0.95, -7.45, 0.54), look_at=(-0.08, -5.45, 0.26), lens=27.0)
    set_cam_key(cam, 794, loc=(45.0 + 3.90, -11.6, 1.48), look_at=(45.0 + 0.15, -7.4, 1.02), lens=25.0)
    set_cam_key(cam, 862, loc=(45.0 + 3.80, -13.2, 1.40), look_at=(45.0 + 0.25, -9.2, 0.98), lens=25.0)
    set_cam_key(cam, 928, loc=(45.0 + 3.45, -14.5, 1.32), look_at=(45.0 - 0.10, -10.5, 1.00), lens=27.0)
    make_cam_step_cut(cam, 794)

    set_vis_tree(runner['root'], True, 794)
    set_vis_tree(runner['root'], False, 929)
    for sp in (spec1, spec2, spec3):
        set_vis_tree(sp['root'], True, 794)
        set_vis_tree(sp['root'], False, 929)
    set_vis_tree(mag_halo, True, 794)
    set_vis_tree(mag_halo, False, 1158)
    # NO SMILING on Track (S07): overwhelmed tense grimacing teeth + sweating panic eyes while uncontrollably surfing at 120 km/h!
    set_face_v3(xj, 794, mouth='grit_teeth', mouth_scale=(1.26, 1.0, 1.22), squeeze_eyes=False, eye_scale=1.24, eye_squint_z=1.08, pupil_scale=0.52, gaze=(0, -0.016), brow_L=(0.036, 0.24), brow_R=(0.036, -0.24), sweat=2, blush_scale=1.2)
    set_face_v3(xj, 858, mouth='scream_huge', mouth_scale=(1.18, 1.0, 1.20), eye_scale=1.30, eye_squint_z=1.18, pupil_scale=0.44, brow_L=(0.042, 0.26), brow_R=(0.042, -0.26), sweat=2)
    set_face_v3(xj, 882, mouth='grit_teeth', mouth_scale=(1.28, 1.0, 1.22), eye_scale=1.22, eye_squint_z=1.02, pupil_scale=0.54, brow_L=(0.034, 0.22), brow_R=(0.034, -0.22), sweat=2)

    for f in range(794, 929):
        u = (f - 794) / 134.0
        xy = 1.0 - 22.0 * u
        # 1. Orange Runner sprints in Lane 1 (X=43.55), then skids & spins stunned toward camera at f=855!
        if f < 855:
            ru = (f - 794) / 61.0
            r_y = -4.2 - 5.2 * ru
            st = math.sin(ru * 7.0 * math.pi)
            key_transform(runner['root'], f, loc=(43.55, r_y, abs(st) * 0.06), rot=(0, 0, math.radians(12.0)))
            key_transform(runner['torso'], f, rot=(math.radians(18.0), 0, 0))
            key_transform(runner['head'], f, rot=(math.radians(-10.0), 0, 0))
            for side, sgn in (('L', 1), ('R', -1)):
                key_transform(runner['legs'][side]['hip'], f, rot=(math.radians(38.0 * st * sgn), 0, 0))
                key_transform(runner['legs'][side]['knee'], f, rot=(math.radians(max(0, 48.0 * st * sgn)), 0, 0))
                key_transform(runner['arms'][side]['shoulder'], f, rot=(math.radians(-42.0 * st * sgn), 0, 0))
                key_transform(runner['arms'][side]['elbow'], f, rot=(math.radians(-68.0), 0, 0))
        else:
            su = min(1.0, (f - 855) / 14.0)
            r_y = -9.4 - 0.7 * (1.0 - (1.0 - su) ** 2)
            key_transform(runner['root'], f, loc=(43.55, r_y, 0.0), rot=(0, 0, math.radians(12.0 + 38.0 * su)))
            key_transform(runner['torso'], f, rot=(math.radians(-10.0 * su), 0, 0))
            key_transform(runner['head'], f, rot=(math.radians(4.0), 0, math.radians(20.0 * su)))
            for side, sgn in (('L', 1), ('R', -1)):
                key_transform(runner['legs'][side]['hip'], f, rot=(0, math.radians(-sgn * 8.0), 0))
                key_transform(runner['legs'][side]['knee'], f, rot=(0, 0, 0))
                key_transform(runner['arms'][side]['shoulder'], f, rot=(math.radians(-20.0), math.radians(-sgn * 42.0), 0))
                key_transform(runner['arms'][side]['elbow'], f, rot=(math.radians(-30.0), 0, 0))

        # 2-4. Three Additional Campus Spectators/Joggers dynamically whipping their heads & jumping in shock as Xiaojiu blasts past!
        spec_defs = [
            # (npc, world_x, world_y, base_yaw_deg, shock_frame, pose_style)
            (spec1, 41.30, -5.6,  82.0, 834, 'hands_head'),   # Yellow hoodie by infield fence!
            (spec2, 41.20, -9.4,  76.0, 856, 'jump_wide'),    # Pink hoodie jumping in startle!
            (spec3, 42.40, -12.6, 54.0, 874, 'recoil_point'), # Mint jogger freezing in lane!
        ]
        for npc, sx_w, sy_w, byaw, sf, style in spec_defs:
            # Compute live angle from spectator to zooming Xiaojiu (`45.55, xy`) so every head snaps & tracks him!
            ang_to_xj = math.degrees(math.atan2(45.55 - sx_w, -(xy - sy_w)))
            rel_yaw = max(-45.0, min(45.0, ang_to_xj - byaw))
            sh_u = min(1.0, max(0.0, (f - sf) / 10.0))
            hop = 0.24 * math.sin(min(1.0, max(0.0, (f - sf) / 12.0)) * math.pi) if f >= sf else 0.0
            key_transform(npc['root'], f, loc=(sx_w, sy_w, hop), rot=(0, 0, math.radians(byaw + rel_yaw * 0.45)))
            key_transform(npc['torso'], f, rot=(math.radians(-12.0 * sh_u), 0, 0))
            key_transform(npc['head'], f, rot=(math.radians(-4.0 * sh_u), 0, math.radians(rel_yaw * 0.55)))
            for side, sgn in (('L', 1), ('R', -1)):
                key_transform(npc['legs'][side]['hip'], f, rot=(0, math.radians(-sgn * 6.0), 0))
                key_transform(npc['legs'][side]['knee'], f, rot=(0, 0, 0))
                if style == 'hands_head':
                    # Hands fly straight up to cheeks/head in classic cartoon disbelief!
                    key_transform(npc['arms'][side]['shoulder'], f, rot=(math.radians(-18.0 - 110.0 * sh_u), math.radians(-sgn * (14.0 + 18.0 * sh_u)), 0))
                    key_transform(npc['arms'][side]['elbow'], f, rot=(math.radians(-20.0 - 65.0 * sh_u), 0, 0))
                elif style == 'jump_wide':
                    # Arms flung wide overhead mid-startle jump!
                    key_transform(npc['arms'][side]['shoulder'], f, rot=(math.radians(-15.0 - 125.0 * sh_u), math.radians(-sgn * (16.0 + 36.0 * sh_u)), 0))
                    key_transform(npc['arms'][side]['elbow'], f, rot=(math.radians(-22.0), 0, 0))
                else:
                    # Recoils backward pointing straight at zooming Xiaojiu!
                    sh_x = -96.0 * sh_u if side == 'L' else -25.0 - 20.0 * sh_u
                    key_transform(npc['arms'][side]['shoulder'], f, rot=(math.radians(sh_x), math.radians(-sgn * (14.0 + 28.0 * sh_u)), 0))
                    key_transform(npc['arms'][side]['elbow'], f, rot=(math.radians(-18.0 if side == 'L' else -48.0), 0, 0))

        # UPRIGHT ANIME HOVERBOARD / SPEED-SKATER MAGLEV SURFING POSE (24cm above red rubber track!)
        buzz = math.sin(f * 4.4)
        bob = 0.04 * math.sin(f * 0.25)
        sw = math.sin(((f - 856) / 8.0) * math.pi) if 856 <= f <= 864 else 0.0
        # Sideways surfer stance (rot_z = +26 deg), leaned forward trying desperately to keep balance!
        key_transform(xj['root'], f, loc=(45.55, xy, 0.24 + bob), rot=(math.radians(8.0), math.radians(-6.0), math.radians(26.0)))
        apply_body_pose_v3(xj, {
            'pelvis_loc': (0, 0, 0.64), 'pelvis': (8.0, 2.5 * buzz, 0), 'torso': (12.0, 0, -14.0), 'chest': (4.0, 0, -10.0),
            'neck': (-4.0, 0, -8.0), 'head': (-6.0, 0, -12.0),
            # Left arm flung back frantically balancing at 120 km/h!
            'shoulder_L': (28.0 + 8.0 * math.sin(f * 0.6), -46.0, 12.0), 'elbow_L': (-18.0, 0, 0), 'hand_L': (0, 0, 0),
            # Right arm clings onto glowing phone & compulsively thumb-swipes at f=860!
            'shoulder_R': (-64.0, -12.0, 0), 'elbow_R': (-48.0, 0, 16.0), 'hand_R': (10.0 - 16.0 * sw, 0, 0),
            'thumb_R': (-48.0 * sw, 0, 0),
            'hip_L': (-18.0 + 3.0 * buzz, -7.0, 0), 'knee_L': (24.0, 0, 0), 'foot_L': (-6.0, 0, 0),
            'hip_R': (14.0 - 3.0 * buzz, 7.0, 0),   'knee_R': (14.0, 0, 0), 'foot_R': (-10.0, 0, 0),
        }, f)
        key_phone_world(f, (45.55 - 0.08, xy - 0.58, 1.30 + bob), (18.0, 0.0, 26.0))
        pulse = 1.0 + 0.14 * math.sin(f * 0.9)
        key_transform(mag_halo, f, loc=(45.55, xy, 0.06), rot=(0, 0, f * 0.35), scale=(pulse, pulse, 1.0))
        key_zap(f, (45.55, xy, 0.42 + bob), 140.0)

    # =========================================================================
    # S08 (f=929..1054, X=90): CAMPUS GATE — STARTLED PANIC GLIDE SUPERCHARGING E-SCOOTER (NO SMILING!)
    # =========================================================================
    set_cam_key(cam, 928, loc=(45.0 + 3.45, -14.5, 1.32), look_at=(45.0 - 0.10, -10.5, 1.00), lens=27.0)
    set_cam_key(cam, 929, loc=(90.0 + 3.10, -10.4, 1.48), look_at=(90.0 - 0.35, -6.5, 0.96), lens=25.0)
    set_cam_key(cam, 995, loc=(90.0 + 2.95, -11.6, 1.42), look_at=(90.0 - 0.45, -7.8, 0.94), lens=25.0)
    set_cam_key(cam, 1054, loc=(90.0 + 2.75, -13.0, 1.38), look_at=(90.0 - 0.55, -10.5, 0.96), lens=25.0)
    make_cam_step_cut(cam, 929)

    set_vis_tree(gate['bat_red'], True, 929)
    set_vis_tree(gate['bat_red'], False, 978)
    set_vis_tree(gate['bat_grn'], True, 978)
    set_vis_tree(gate['chg_ring'], True, 976)
    set_vis_tree(gate['chg_ring'], False, 1006)
    set_vis_tree(sc_owner['root'], True, 929)
    set_vis_tree(sc_owner['root'], False, 1055)
    set_vis_tree(gate_passer['root'], True, 929)
    set_vis_tree(gate_passer['root'], False, 1055)

    # NO SMILING at E-Scooter (S08): tense worried face -> shocked wide-eyed panic when scooter explodes to 100% and blasts off!
    set_face_v3(xj, 929, mouth='grit_teeth', mouth_scale=(1.22, 1.0, 1.16), eye_scale=1.22, eye_squint_z=1.06, pupil_scale=0.56, gaze=(0, -0.015), brow_L=(0.032, 0.22), brow_R=(0.032, -0.22), sweat=2)
    set_face_v3(xj, 975, mouth='uhoh_o', mouth_scale=(1.28, 1.0, 1.32), eye_scale=1.34, eye_squint_z=1.22, pupil_scale=0.38, gaze=(-0.018, 0.0), brow_L=(0.044, 0.28), brow_R=(0.044, -0.28), sweat=2)
    set_face_v3(xj, 1008, mouth='grit_teeth', mouth_scale=(1.26, 1.0, 1.20), eye_scale=1.24, eye_squint_z=1.08, pupil_scale=0.50, brow_L=(0.036, 0.24), brow_R=(0.036, -0.24), sweat=2)

    for f in range(929, 1055):
        u = (f - 929) / 125.0
        # Upright uncontrolled trembling maglev glide on right lane (X=90.75) from Y=-0.5 -> -16.5!
        xy = -0.5 - 16.0 * u
        buzz = math.sin(f * 4.5)
        bob = 0.04 * math.sin(f * 0.24)
        # Startled flinch/recoil arm right as E-Scooter sparks 100% & launches!
        flinch = math.sin(min(1.0, max(0.0, (f - 972) / 24.0)) * math.pi)
        key_transform(xj['root'], f, loc=(90.75, xy, 0.26 + bob), rot=(math.radians(-4.0 - 5.0 * flinch), 0, math.radians(-14.0)))
        apply_body_pose_v3(xj, {
            'pelvis_loc': (0, 0, 0.64), 'pelvis': (-4.0, 2.5 * buzz, 0), 'torso': (-4.0 - 6.0 * flinch, 0, 0), 'chest': (0, 0, 0),
            'neck': (0, 0, 0), 'head': (4.0 - 6.0 * flinch, 0, -24.0 * flinch),
            # Left arm recoils upward in startle ('我去把车充爆了?!')
            'shoulder_L': (-38.0 - 84.0 * flinch, -36.0 - 18.0 * flinch, 0), 'elbow_L': (-62.0, 0, 0), 'hand_L': (0, 0, 0),
            # Right arm tightly clutches phone!
            'shoulder_R': (-62.0, -14.0, 0), 'elbow_R': (-48.0, 0, 14.0), 'hand_R': (10.0, 0, 0),
            'hip_L': (-6.0 + 3.5 * buzz, -5.0, 0), 'knee_L': (10.0, 0, 0), 'foot_L': (12.0, 0, 0),
            'hip_R': (6.0 - 3.5 * buzz, 5.0, 0),   'knee_R': (14.0, 0, 0), 'foot_R': (12.0, 0, 0),
        }, f)
        key_phone_world(f, (90.75 - 0.16, xy - 0.42, 1.28 + bob), (18.0, 0.0, -14.0))
        pulse = 1.05 + 0.18 * math.sin(f * 1.0)
        key_transform(mag_halo, f, loc=(90.75, xy, 0.06), rot=(0, 0, f * 0.40), scale=(pulse, pulse, 1.0))
        key_zap(f, (90.75, xy, 0.48 + bob), 210.0 if 972 <= f <= 992 else 130.0)

        # E-Scooter sits dead at (-1.05, -6.5) until f=978 -> pops wheelie & BLASTS OFF along -Y!!
        if f < 978:
            key_transform(gate['scooter'], f, loc=(-1.05, -6.5, 0.0), rot=(0, 0, 0))
            # Stunned Scooter Owner stands helplessly beside his 0% dead scooter scratching his head!
            bob_o = 0.02 * math.sin(f * 0.25)
            key_transform(sc_owner['root'], f, loc=(90.0 - 2.15, -6.3, 0.0), rot=(0, 0, math.radians(65.0)))
            key_transform(sc_owner['torso'], f, rot=(math.radians(10.0), 0, 0))
            key_transform(sc_owner['head'], f, rot=(math.radians(12.0), math.radians(6.0 * math.sin(f * 0.2)), 0))
            key_transform(sc_owner['arms']['L']['shoulder'], f, rot=(math.radians(-125.0), math.radians(-18.0), 0))
            key_transform(sc_owner['arms']['L']['elbow'], f, rot=(math.radians(-78.0), 0, 0))
            key_transform(sc_owner['arms']['R']['shoulder'], f, rot=(math.radians(-22.0), math.radians(14.0), 0))
            key_transform(sc_owner['arms']['R']['elbow'], f, rot=(math.radians(-42.0), 0, 0))
            for side in ('L', 'R'):
                key_transform(sc_owner['legs'][side]['hip'], f, rot=(0, 0, 0))
                key_transform(sc_owner['legs'][side]['knee'], f, rot=(0, 0, 0))
        else:
            su = (f - 978) / 76.0
            sy = -6.5 - 18.0 * (su * su)
            wheelie = 18.0 * math.sin(min(1.0, su * 3.0) * math.pi)
            key_transform(gate['scooter'], f, loc=(-1.05, sy, 0.0), rot=(math.radians(-wheelie), 0, 0))
            if f <= 1005:
                ru = (f - 976) / 29.0
                key_transform(gate['chg_ring'], f, scale=(0.4 + 2.0 * ru, 0.4 + 2.0 * ru, 1.0))
            # Scooter Owner JUMPS in shock then frantically chases after his runaway supercharged scooter!!
            cu = (f - 978) / 76.0
            hop_o = 0.28 * math.sin(min(1.0, (f - 978) / 10.0) * math.pi) if f < 988 else abs(math.sin((f - 988) * 0.45)) * 0.08
            chase_y = -6.3 - 3.6 * max(0.0, (f - 986) / 68.0)
            st_o = math.sin((f - 986) * 0.45) if f >= 986 else 0.0
            key_transform(sc_owner['root'], f, loc=(90.0 - 2.05, chase_y, hop_o), rot=(0, 0, math.radians(65.0 - 52.0 * min(1.0, cu * 4.0))))
            key_transform(sc_owner['torso'], f, rot=(math.radians(16.0 if f >= 986 else -12.0), 0, 0))
            key_transform(sc_owner['head'], f, rot=(math.radians(-6.0), 0, 0))
            for side, sgn in (('L', 1), ('R', -1)):
                key_transform(sc_owner['arms'][side]['shoulder'], f, rot=(math.radians(-115.0 + 18.0 * st_o * sgn), math.radians(-sgn * 26.0), 0))
                key_transform(sc_owner['arms'][side]['elbow'], f, rot=(math.radians(-22.0), 0, 0))
                key_transform(sc_owner['legs'][side]['hip'], f, rot=(math.radians(34.0 * st_o * sgn), 0, 0))
                key_transform(sc_owner['legs'][side]['knee'], f, rot=(math.radians(max(0.0, 42.0 * st_o * sgn)), 0, 0))

        # Sidewalk Campus Bystander outside the Milk Tea Shop whipping head in amazement!
        ang_g = math.degrees(math.atan2(90.75 - (90.0 - 4.7), -(xy - (-3.8))))
        rel_g = max(-42.0, min(42.0, ang_g - 78.0))
        sh_g = min(1.0, max(0.0, (f - 952) / 12.0))
        key_transform(gate_passer['root'], f, loc=(90.0 - 4.75, -3.8, 0.14), rot=(0, 0, math.radians(78.0 + rel_g * 0.45)))
        key_transform(gate_passer['torso'], f, rot=(math.radians(-10.0 * sh_g), 0, 0))
        key_transform(gate_passer['head'], f, rot=(0, 0, math.radians(rel_g * 0.55)))
        for side, sgn in (('L', 1), ('R', -1)):
            key_transform(gate_passer['arms'][side]['shoulder'], f, rot=(math.radians(-20.0 - 102.0 * sh_g), math.radians(-sgn * 26.0), 0))
            key_transform(gate_passer['arms'][side]['elbow'], f, rot=(math.radians(-24.0 - 50.0 * sh_g), 0, 0))
            key_transform(gate_passer['legs'][side]['hip'], f, rot=(0, 0, 0))
            key_transform(gate_passer['legs'][side]['knee'], f, rot=(0, 0, 0))

    # =========================================================================
    # S09 (f=1055..1157, X=140): CITY AVENUE — BOLT-UPRIGHT OVERWHELMED STATUE AS CITY SHAKES!
    # =========================================================================
    set_cam_key(cam, 1054, loc=(90.0 + 2.75, -13.0, 1.38), look_at=(90.0 - 0.55, -10.5, 0.96), lens=25.0)
    set_cam_key(cam, 1055, loc=(140.0 + 0.3, -15.8, 1.75), look_at=(140.0, -7.5, 1.45), lens=24.0)
    set_cam_key(cam, 1157, loc=(140.0 + 0.2, -16.8, 1.55), look_at=(140.0, -12.2, 1.10), lens=25.0)
    make_cam_step_cut(cam, 1055)

    # Stiff, stunned, sweating overwhelmed expression (NO smiling!) while shaking an entire city avenue!
    set_face_v3(xj, 1055, mouth='uhoh_o', mouth_scale=(1.10, 1.0, 1.12), eye_scale=1.22, eye_squint_z=1.10, pupil_scale=0.52, gaze=(0, -0.015), brow_L=(0.032, 0.20), brow_R=(0.032, -0.20), sweat=2, blush_scale=0.8)

    for f in range(1055, 1158):
        u = (f - 1055) / 102.0
        xy = -3.0 - 9.8 * u
        buzz = math.sin(f * 4.8)
        bob = 0.04 * math.sin(f * 0.22)
        sw20 = math.sin(((f - 1104) / 8.0) * math.pi) if 1104 <= f <= 1112 else 0.0
        # Iconic bolt-upright motionless statue gliding straight toward camera (100% seamless into S10 upright pebble dread!)
        key_transform(xj['root'], f, loc=(140.0, xy, 0.28 + bob), rot=(0, 0, 0))
        apply_body_pose_v3(xj, {
            'pelvis_loc': (0, 0, 0.64), 'pelvis': (0, 2.5 * buzz, 0), 'torso': (6.0, 0, 0), 'chest': (4.0, 0, 0),
            'neck': (4.0, 0, 0), 'head': (14.0, 0, 0),  # calmly scrolling phone like standing on a quiet subway!
            'shoulder_L': (-50.0, 26.0, 0), 'elbow_L': (-56.0, 0, -18.0), 'hand_L': (10.0, 0, 0),
            'shoulder_R': (-50.0, -26.0, 0), 'elbow_R': (-56.0, 0, 18.0), 'hand_R': (10.0 - 16.0 * sw20, 0, 0),
            'thumb_R': (-48.0 * sw20, 0, 0),
            'hip_L': (0, -4.0 + 2.0 * buzz, 0), 'knee_L': (0, 0, 0), 'foot_L': (14.0, 0, 0),
            'hip_R': (0, 4.0 - 2.0 * buzz, 0),  'knee_R': (0, 0, 0), 'foot_R': (14.0, 0, 0),
        }, f)
        key_phone_world(f, (140.0, xy - 0.39, 1.24 + bob), (22.0, 0.0, 180.0))
        pulse = 1.15 + 0.22 * math.sin(f * 1.1)
        key_transform(mag_halo, f, loc=(140.0, xy, 0.07), rot=(0, 0, f * 0.45), scale=(pulse, pulse, 1.0))
        key_zap(f, (140.0, xy, 0.50 + bob), 175.0)

        # Shake EVERY traffic light & parked car wildly in sync with the orchestra!
        for si, sh in enumerate(city['shakers']):
            ph = f * 1.35 + si * 1.1
            hop = 0.14 * abs(math.sin(ph))
            tilt = math.radians(7.5 * math.sin(ph * 1.1))
            orig = sh.location
            key_transform(sh, f, loc=(orig.x, orig.y, hop), rot=(0, tilt, 0))

    # =========================================================================
    # S10 (f=1158..1258, X=140): DRAMATIC MACRO FORESHADOWING — THE TINY PEBBLE!
    # =========================================================================
    # First half (f=1158..1208): Road-level macro shot on tiny pebble + crackling blue sneaker sliding in slow-mo toward it!
    set_cam_key(cam, 1157, loc=(140.0 + 0.2, -16.8, 1.35), look_at=(140.0, -12.2, 0.85), lens=25.0)
    set_cam_key(cam, 1158, loc=(140.0 + 0.72, -15.65, 0.20), look_at=(140.0, -14.70, 0.12), lens=38.0, dof_dist=1.15, fstop=2.8)
    set_cam_key(cam, 1208, loc=(140.0 + 0.56, -15.48, 0.18), look_at=(140.0, -14.78, 0.10), lens=44.0, dof_dist=0.92, fstop=2.8)
    make_cam_step_cut(cam, 1158)

    # Second half (f=1209..1258): Hard dramatic whip to Xiaojiu's pinpoint-pupil terror close-up ('别碰我脚趾!!!')!
    set_cam_key(cam, 1209, loc=(140.0 + 0.18, -16.10, 0.74), look_at=(140.0, -14.35, 0.64), lens=34.0)
    set_cam_key(cam, 1258, loc=(140.0 + 0.14, -15.95, 0.72), look_at=(140.0, -14.55, 0.64), lens=40.0)
    make_cam_step_cut(cam, 1209)

    set_vis_tree(city['peb_ring'], True, 1158)
    set_vis_tree(city['peb_ring'], False, 1263)
    set_face_v3(xj, 1158, mouth='scream_huge', mouth_scale=(1.32, 1.0, 1.35), eye_scale=1.38, eye_squint_z=1.24, pupil_scale=0.32, gaze=(0.0, -0.022), brow_L=(0.048, 0.30), brow_R=(0.048, -0.30), head_squash=(0.88, 0.88, 1.16), sweat=2)

    for f in range(1158, 1259):
        u = (f - 1158) / 100.0
        # Slow-motion dread! Xiaojiu upright sliding feet-first toward the tiny pebble at Y=-14.8!
        xy = -13.65 - 1.02 * u
        key_transform(xj['root'], f, loc=(140.0, xy, 0.03), rot=(0, 0, 0))
        apply_body_pose_v3(xj, {
            'pelvis_loc': (0, 0, 0.64), 'pelvis': (-8.0, 0, 0), 'torso': (-10.0, 0, 0), 'chest': (-4.0, 0, 0),
            'neck': (14.0, 0, 0), 'head': (26.0, 0, 0),  # staring down in pure horror at his own foot approaching pebble!
            'shoulder_L': (-38.0, -52.0, 0), 'elbow_L': (-30.0, 0, 0), 'hand_L': (0, 0, 0),
            'shoulder_R': (-55.0, -12.0, 0), 'elbow_R': (-45.0, 0, 0), 'hand_R': (0, 0, 0),
            'hip_L': (-28.0, 0, 0), 'knee_L': (8.0, 0, 0), 'foot_L': (-18.0, 0, 0),  # toe stretched straight toward pebble!
            'hip_R': (12.0, 0, 0), 'knee_R': (12.0, 0, 0), 'foot_R': (0, 0, 0),
        }, f)
        key_phone_world(f, (140.0 - 0.24, xy - 0.38, 1.02), (20.0, 0, 0))
        key_zap(f, (140.0, xy - 0.15, 0.25), 140.0)
        # Pulse red warning ring around tiny pebble!
        ps = 0.85 + 0.35 * math.sin(f * 0.45)
        key_transform(city['peb_ring'], f, scale=(ps, ps, 1.0))

    # =========================================================================
    # S11 (f=1259..1449, X=140): PEBBLE TING -> NUCLEAR CYAN DOME -> SOUL LEAVING BODY & ROCKET LAUNCH!!
    # =========================================================================
    set_cam_key(cam, 1258, loc=(140.0 + 0.14, -15.95, 0.72), look_at=(140.0, -14.55, 0.64), lens=40.0)
    # Wide epic blast shot (f=1259..1320) watching the giant cyan shockwave dome engulf the avenue!
    set_cam_key(cam, 1259, loc=(140.0 + 4.8, -22.5, 3.2), look_at=(140.0, -14.8, 2.2), lens=24.0)
    set_cam_key(cam, 1320, loc=(140.0 + 5.6, -24.5, 4.4), look_at=(140.0, -14.8, 3.6), lens=22.0)
    make_cam_step_cut(cam, 1259)

    # Hero vertical rocket-launch tracking shot (f=1321..1449): Translucent Ghost Soul shoots ahead of Plasma-Rocket Xiaojiu through clouds!
    set_cam_key(cam, 1321, loc=(140.0 + 2.6, -18.8, 4.8), look_at=(140.0, -14.8, 5.2), lens=24.0)
    set_cam_key(cam, 1385, loc=(140.0 + 3.0, -19.5, 19.5), look_at=(140.0, -14.8, 20.2), lens=24.0)
    set_cam_key(cam, 1449, loc=(140.0 + 3.2, -20.2, 36.5), look_at=(140.0, -14.8, 37.5), lens=24.0)
    make_cam_step_cut(cam, 1321)

    set_vis_tree(city['nuke_dome'], True, 1263)
    set_vis_tree(city['nuke_dome'], False, 1321)
    set_vis_tree(city['rocket_jets'], True, 1315)
    set_vis_tree(soul, True, 1315)

    for f in range(1259, 1450):
        if f < 1321:
            nu = max(0.0, (f - 1263) / 57.0)
            sc = 0.2 + 12.5 * (1.0 - (1.0 - nu) ** 2)
            key_transform(city['nuke_dome'], f, scale=(sc, sc, sc * 0.78))
            rz = 0.05 + (4.5 * max(0.0, (f - 1295) / 26.0) ** 2)
            key_transform(xj['root'], f, loc=(140.0, -14.8, rz), rot=(0, 0, 0))
            key_transform(soul, f, loc=(140.0, -14.8, rz + 1.8), rot=(0, 0, 0))
            key_transform(city['rocket_jets'], f, loc=(0.0, -14.8, rz), scale=(1.0, 1.0, 1.0))
            key_phone_world(f, (140.0 - 0.22, -15.15, rz + 1.05), (15.0, 0, 0))
            key_zap(f, (140.0, -14.8, rz + 0.8), 450.0)
        else:
            lu = (f - 1321) / 128.0
            rz = 4.2 + 33.5 * lu
            vib = math.sin(f * 3.8)
            # Body rockets straight up rigidly on twin cyan plasma jet columns, clutching phone!
            key_transform(xj['root'], f, loc=(140.0 + 0.06 * vib, -14.8, rz), rot=(0, math.radians(4.0 * vib), 0))
            apply_body_pose_v3(xj, {
                'pelvis_loc': (0, 0, 0.64), 'pelvis': (0, 0, 0), 'torso': (0, 0, 0), 'chest': (0, 0, 0),
                'neck': (-10.0, 0, 0), 'head': (-18.0, 4.0 * vib, 0),
                'shoulder_L': (-132.0, 52.0, 0), 'elbow_L': (-12.0, 0, 0), 'hand_L': (0, 0, 0),
                'shoulder_R': (-62.0, -14.0, 0), 'elbow_R': (-48.0, 0, 0), 'hand_R': (0, 0, 0),
                'hip_L': (0, -4.0, 0), 'knee_L': (0, 0, 0), 'foot_L': (30.0, 0, 0),
                'hip_R': (0, 4.0, 0), 'knee_R': (0, 0, 0), 'foot_R': (30.0, 0, 0),
            }, f)
            # Glowing Ghost Soul floats 1.8m ABOVE Xiaojiu wobbling upward toward Mars!!
            key_transform(soul, f, loc=(140.0 + 0.25 * math.sin(f * 0.22), -14.8, rz + 1.85 + 0.35 * lu), rot=(math.radians(-12.0), math.radians(10.0 * math.cos(f * 0.2)), 0))
            key_transform(city['rocket_jets'], f, loc=(0.0, -14.8, rz), scale=(1.1 + 0.25 * abs(vib), 1.1 + 0.25 * abs(vib), 1.2 + 0.3 * abs(vib)))
            key_phone_world(f, (140.0 - 0.16, -15.22, rz + 1.10), (15.0, 0, 180.0))
            key_zap(f, (140.0, -14.8, rz + 0.4), 260.0)

    # Continuous 30fps animated TV Static Snow & blazing cyan arcs across entire Scene B!
    for f in range(632, 1450):
        set_tv_static(xj, 1.0, f, seed_val=float((f * 41) % 997) * 0.73)
        for ai, arc in enumerate(xj['elec_arcs']):
            ang = (f * 0.75 + ai * 1.45) % (2.0 * math.pi)
            flick = 2.05 * (0.78 + 0.55 * ((f + ai * 3) % 2))
            key_transform(arc, f, rot=(0.45 * math.sin(ang), -0.45 * math.cos(ang), ang), scale=(flick, flick, flick))

    return scene


def main():
    aspect, proofs, f_start, f_end, samples = parse_args()
    out_dir = ROOT / 'frames' / f'full_{aspect}'
    proof_dir = ROOT / 'frames' / 'proofs_full'
    out_dir.mkdir(parents=True, exist_ok=True)
    proof_dir.mkdir(parents=True, exist_ok=True)

    scene = build_scene_b(aspect=aspect, samples=12 if proofs else samples)
    if proofs:
        for f in (660, 755, 862, 984, 1110, 1185, 1355):
            scene.frame_set(f)
            p = proof_dir / f'sceneB_{aspect}_f{f:04d}.png'
            scene.render.filepath = str(p)
            bpy.ops.render.render(write_still=True)
            print(f'PROOF: {p}', flush=True)
    else:
        for f in range(f_start, f_end + 1):
            p = out_dir / f'f_{f:04d}.png'
            if p.exists() and p.stat().st_size > 20000:
                continue
            scene.frame_set(f)
            scene.render.filepath = str(p)
            bpy.ops.render.render(write_still=True)
            if (f - f_start) % 30 == 0 or f == f_end:
                print(f'SceneB[{aspect}] {f}/{f_end}', flush=True)


if __name__ == '__main__':
    main()
