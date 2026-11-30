"""EP04 Scene C: Low Earth Orbit + ISS Cupola + Re-entry Meteor + Dorm 404 Recovery + Dead-Silent Punchline!
Frames 1450..2225 (S12..S17, Dual-Aspect 9:16 & 16:9).

3 Seamless Worlds (Dorm 404 stays at exact X=0.0 matching Act 1 lighting/props 100% pixel-for-pixel!):
- Space Orbit World (X=-60): Curved stylized blue/green Earth + glowing atmosphere halo + 3 pulsing cyan TV-static radio rings + 140 stars + blazing re-entry meteor fireball!
- ISS Cupola Module (X=-25): Arched futuristic orbital observation window + illuminated dashboard + stunned Q-version Astronaut + floating 3D red Heart ('顺手点个赞~')!
- Sunny Dorm 404 Return (X=0): Reuses exact zero-Z-fighting `build_dorm_act1_world` for S13d crash landing -> S14 joyous recovery -> S15 3.5s timpani temptation push-in -> S16 macro thumb swipe -> S17 dead-silent flop & mechanical thumb swipes!
"""
import math
import random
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
    hex_to_rgba,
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
    build_dorm_act1_world,
    create_hero_phone_v2,
    create_floor_impact_fx,
)
from npc_characters import create_astronaut_npc


def parse_args():
    argv = sys.argv[sys.argv.index('--') + 1 :] if '--' in sys.argv else []
    proofs = '--proofs' in argv
    aspect = '9x16'
    if '--aspect' in argv:
        aspect = argv[argv.index('--aspect') + 1]
    f_start, f_end = 1450, 2225
    if '--start' in argv:
        f_start = int(argv[argv.index('--start') + 1])
    if '--end' in argv:
        f_end = int(argv[argv.index('--end') + 1])
    samples = 14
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


def set_cam_key(cam, frame, loc, look_at, lens=28.0, dof_dist=None, fstop=3.2):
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


def _make_earth_mat():
    """Vibrant stylized Pixar Earth shader: deep cobalt ocean + emerald continents + icy poles!"""
    mat = bpy.data.materials.new('StylizedEarthMat')
    nt = mat.node_tree
    nodes, links = nt.nodes, nt.links
    bsdf = nodes.get('Principled BSDF')

    tc = nodes.new('ShaderNodeTexCoord')
    noise = nodes.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value = 2.6
    noise.inputs['Detail'].default_value = 5.0
    noise.inputs['Roughness'].default_value = 0.52

    ramp = nodes.new('ShaderNodeValToRGB')
    e0 = ramp.color_ramp.elements[0]
    e0.position = 0.44
    e0.color = hex_to_rgba('#0369A1', 1.0)  # vibrant ocean blue
    e1 = ramp.color_ramp.elements[1]
    e1.position = 0.56
    e1.color = hex_to_rgba('#22C55E', 1.0)  # emerald land
    e2 = ramp.color_ramp.elements.new(0.72)
    e2.color = hex_to_rgba('#86EFAC', 1.0)  # highland light green

    links.new(tc.outputs['Object'], noise.inputs['Vector'])
    links.new(noise.outputs['Fac'], ramp.inputs['Fac'])
    links.new(ramp.outputs['Color'], bsdf.inputs['Base Color'])
    links.new(ramp.outputs['Color'], bsdf.inputs['Emission Color'])
    bsdf.inputs['Emission Strength'].default_value = 0.35
    bsdf.inputs['Roughness'].default_value = 0.42
    bsdf.inputs['Coat Weight'].default_value = 0.35
    return mat


def _build_starfield(parent, col, seed=404, count=140, radius_min=18.0, radius_max=34.0):
    rng = random.Random(seed)
    mats = [
        make_mat('StarWhite', '#FFFFFF', roughness=0.1, emission='#FFFFFF', emission_strength=6.5),
        make_mat('StarCyan', '#BAE6FD', roughness=0.1, emission='#7DD3FC', emission_strength=6.0),
        make_mat('StarGold', '#FEF08A', roughness=0.1, emission='#FDE047', emission_strength=5.5),
    ]
    for i in range(count):
        theta = rng.uniform(0, 2.0 * math.pi)
        phi = rng.uniform(-0.55, 0.78)
        r = rng.uniform(radius_min, radius_max)
        sx = r * math.cos(phi) * math.cos(theta)
        sy = r * math.cos(phi) * math.sin(theta)
        sz = r * math.sin(phi)
        rad = rng.uniform(0.055, 0.14)
        st = make_sphere(f'Star_{seed}_{i}', rad, segments=8, rings=6, loc=(sx, sy, sz), mat=mats[i % 3], parent=parent, col=col)
        st.visible_shadow = False


def build_space_orbit_world(col, ox=-60.0):
    """Low Earth Orbit with curved vibrant Earth, atmosphere glow, expanding cyan static rings, and Re-entry fireball!"""
    root = make_empty('SpaceOrbitWorld', (ox, 0, 0), col=col)
    _build_starfield(root, col, seed=1450, count=140, radius_min=16.0, radius_max=32.0)

    # Curved stylized Earth below/behind Xiaojiu
    m_earth = _make_earth_mat()
    m_atmo = make_mat('EarthAtmoHalo', '#38BDF8', roughness=0.1, emission='#38BDF8', emission_strength=3.6, alpha=0.22)
    m_ring = make_mat('GlobalStaticRing', '#7DD3FC', roughness=0.08, emission='#38BDF8', emission_strength=7.8, alpha=0.68)
    m_cloud = make_mat('OrbCloud', '#FFFFFF', roughness=0.7, emission='#E0F2FE', emission_strength=0.45, alpha=0.75)

    earth_piv = make_empty('EarthPivot', (0.0, 12.5, -13.0), parent=root, col=col)
    earth = make_sphere('EarthSphere', 13.0, segments=56, rings=36, loc=(0, 0, 0), mat=m_earth, parent=earth_piv, col=col)
    earth.visible_shadow = False
    atmo = make_sphere('EarthAtmo', 13.48, segments=48, rings=30, loc=(0, 0, 0), mat=m_atmo, parent=earth_piv, col=col)
    atmo.visible_shadow = False

    # Fluffy orbital cloud arcs hugging Earth's horizon
    for ci, (ang_z, ang_x, rad_c) in enumerate([(-0.3, 0.25, 1.8), (0.2, 0.35, 2.2), (0.55, 0.18, 1.6), (-0.55, 0.12, 1.9)]):
        cx = 13.25 * math.sin(ang_z)
        cy = -13.25 * math.cos(ang_z) * math.sin(ang_x)
        cz = 13.25 * math.cos(ang_z) * math.cos(ang_x)
        cl = make_sphere(f'OrbCld_{ci}', rad_c, scale=(1.7, 0.85, 0.42), segments=24, rings=16, loc=(cx, cy, cz), mat=m_cloud, parent=earth_piv, col=col)
        cl.visible_shadow = False

    # 3 Expanding Cyan TV-Static Radio Wave Rings pulsing across Earth!
    static_rings = []
    for ri in range(3):
        rg = make_torus_arc(
            f'GlobalStaticRing_{ri}', major_r=1.0, minor_r=0.045, arc_start=0.0, arc_end=math.pi * 2.0,
            major_seg=48, loc=(0.0, 2.8, 0.2), rot=(math.radians(72.0), 0, 0), mat=m_ring, parent=root, col=col,
        )
        rg.visible_shadow = False
        static_rings.append(rg)

    # Blazing Re-entry Fireball Cone (`S13c`, f=1761..1788)
    m_fire_out = make_mat('ReentryFireOuter', '#F97316', roughness=0.1, emission='#F97316', emission_strength=9.0, alpha=0.68)
    m_fire_in = make_mat('ReentryFireCore', '#FEF08A', roughness=0.1, emission='#38BDF8', emission_strength=11.0, alpha=0.82)
    meteor = make_empty('ReentryMeteor', (0, 0, 0), parent=root, col=col)
    mc1 = make_sphere('MeteorHead', 0.95, scale=(1.0, 1.0, 1.35), segments=28, rings=18, loc=(0, 0, 0), mat=m_fire_out, parent=meteor, col=col)
    mc2 = make_cylinder('MeteorTailOuter', 0.95, 0.08, 4.8, segments=24, loc=(0, 0, 2.4), mat=m_fire_out, parent=meteor, col=col)
    mc3 = make_cylinder('MeteorTailCore', 0.45, 0.05, 3.6, segments=20, loc=(0, 0, 1.8), mat=m_fire_in, parent=meteor, col=col)
    for o in (mc1, mc2, mc3):
        o.visible_shadow = False

    # Crisp space sunlight + blue Earth-shine fill!
    lk = add_light('SpaceSun', 'AREA', energy=950.0, color='#FFFBEB', loc=(ox - 8.0, -7.0, 6.5), size=4.0, col=col)
    aim_object_at(lk, (ox, 0.0, 0.5))
    lf = add_light('EarthShineFill', 'AREA', energy=420.0, color='#38BDF8', loc=(ox + 2.0, 2.0, -5.5), size=6.0, col=col)
    lf.data.use_shadow = False
    aim_object_at(lf, (ox, 0.0, 0.8))

    return {'root': root, 'earth_piv': earth_piv, 'static_rings': static_rings, 'meteor': meteor}


def build_iss_cupola_world(col, ox=-25.0):
    """Futuristic Q-version ISS Observation Cupola + Earth backdrop + Glowing 3D Red Heart ('顺手点个赞~')!"""
    root = make_empty('ISSCupolaWorld', (ox, 0, 0), col=col)
    _build_starfield(root, col, seed=1651, count=90, radius_min=14.0, radius_max=26.0)

    m_hull = make_mat('ISSHullWhite', '#E2E8F0', roughness=0.32, metallic=0.35, coat=0.35)
    m_frame = make_mat('ISSFrameDark', '#334155', roughness=0.28, metallic=0.72)
    m_cyan = make_mat('ISSCyanLED', '#38BDF8', roughness=0.1, emission='#38BDF8', emission_strength=6.0)
    m_amber = make_mat('ISSAmberLED', '#F59E0B', roughness=0.1, emission='#F59E0B', emission_strength=5.5)
    m_glass = make_mat('ISSWindowGlass', '#BAE6FD', roughness=0.05, coat=1.0, alpha=0.12)
    m_earth = _make_earth_mat()

    # Distant glowing Earth arc visible outside the ISS Cupola window!
    e_bg = make_sphere('ISSEarthBg', 11.5, segments=48, rings=30, loc=(0.0, 12.0, -10.5), mat=m_earth, parent=root, col=col)
    e_bg.visible_shadow = False

    # ISS Cupola Interior Cabin (Y: -3.2 .. +0.0) with large arched front viewport wall at Y = 0.0!
    make_rbox('ISSFloor', (4.4, 3.6, 0.16), bevel=0.02, loc=(0, -1.8, -0.08), mat=m_frame, parent=root, col=col)
    make_rbox('ISSCeil', (4.4, 3.6, 0.16), bevel=0.02, loc=(0, -1.8, 2.78), mat=m_hull, parent=root, col=col)
    for sx in (-1, 1):
        make_rbox(f'ISSSide_{sx}', (0.18, 3.6, 2.9), bevel=0.02, loc=(sx * 2.15, -1.8, 1.35), mat=m_hull, parent=root, col=col)
        make_rbox(f'ISSStrip_{sx}', (0.04, 3.2, 0.08), bevel=0.01, loc=(sx * 2.04, -1.8, 2.35), mat=m_cyan, parent=root, col=col)
    make_rbox('ISSBackWall', (4.4, 0.18, 2.9), bevel=0.02, loc=(0, -3.55, 1.35), mat=m_hull, parent=root, col=col)

    # Front Cupola Window Wall at Y = 0.0 (Big wide opening X=-1.25..+1.25, Z=0.72..2.22!)
    make_rbox('ISSWinBot', (4.4, 0.24, 0.74), bevel=0.03, loc=(0, 0.0, 0.37), mat=m_frame, parent=root, col=col)
    make_rbox('ISSWinTop', (4.4, 0.24, 0.65), bevel=0.03, loc=(0, 0.0, 2.54), mat=m_frame, parent=root, col=col)
    for sx in (-1, 1):
        make_rbox(f'ISSWinSide_{sx}', (0.95, 0.24, 1.65), bevel=0.03, loc=(sx * 1.72, 0.0, 1.48), mat=m_frame, parent=root, col=col)
    # Sleek glowing frame trim (open crystal-clear optical viewport so space & Xiaojiu shine razor-sharp!)
    make_rbox('ISSWinGlowBot', (2.52, 0.26, 0.05), bevel=0.01, loc=(0, 0.0, 0.74), mat=m_cyan, parent=root, col=col)
    make_rbox('ISSWinGlowTop', (2.52, 0.26, 0.05), bevel=0.01, loc=(0, 0.0, 2.22), mat=m_cyan, parent=root, col=col)

    # Futuristic control console inside cupola right under the window!
    make_rbox('ISSConsole', (2.2, 0.56, 0.68), bevel=0.05, loc=(0, -0.44, 0.34), mat=m_hull, parent=root, col=col)
    for bi, (bx, bmat) in enumerate([(-0.62, m_cyan), (-0.20, m_amber), (0.22, m_cyan), (0.64, m_amber)]):
        bt = make_rbox(f'ISSBtn_{bi}', (0.30, 0.16, 0.04), bevel=0.01, loc=(bx, -0.44, 0.70), rot=(-0.2, 0, 0), mat=bmat, parent=root, col=col)
        bt.visible_shadow = False

    # Iconic 3D Glowing Red Heart / Like Icon (`LikeHeart3D`) that Xiaojiu taps outside the window ('顺手点个赞~')!
    m_heart = make_mat('LikeHeartRed', '#F43F5E', roughness=0.14, coat=0.75, emission='#F43F5E', emission_strength=4.2)
    m_heart_ring = make_mat('LikeHeartHalo', '#FDA4AF', roughness=0.1, emission='#FB7185', emission_strength=6.0)
    heart = make_empty('LikeHeart3D', (0, 0, 0), parent=root, col=col)
    for sx in (-1, 1):
        make_sphere(f'HeartLobe_{sx}', 0.14, scale=(1.05, 0.62, 1.05), loc=(sx * 0.105, 0, 0.06), mat=m_heart, parent=heart, col=col)
    make_cylinder('HeartTip', 0.21, 0.012, 0.28, segments=20, loc=(0, 0, -0.10), rot=(math.pi, 0, 0), mat=m_heart, parent=heart, col=col)
    hr = make_torus_arc('HeartHaloRing', 0.34, 0.018, 0, math.pi * 2, major_seg=28, rot=(math.pi / 2, 0, 0), mat=m_heart_ring, parent=heart, col=col)
    for ch in heart.children:
        ch.visible_shadow = False

    # ISS Cabin Lighting + Exterior Space Rim!
    l_in = add_light('ISSCabinKey', 'AREA', energy=160.0, color='#E0F2FE', loc=(ox, -1.6, 2.45), size=1.8, col=col)
    l_in.data.use_shadow = False
    aim_object_at(l_in, (ox, -1.2, 1.0))
    l_out = add_light('ISSExtSun', 'AREA', energy=680.0, color='#FFFBEB', loc=(ox - 3.5, 4.8, 3.6), size=3.5, col=col)
    aim_object_at(l_out, (ox, 1.8, 1.4))

    return {'root': root, 'heart': heart}


def build_scene_c(aspect='9x16', samples=14):
    clear_scene()
    scene = bpy.context.scene
    res_x, res_y = (1080, 1920) if aspect == '9x16' else (1920, 1080)
    configure_eevee_studio(
        scene, res_x=res_x, res_y=res_y, fps=30, samples=samples,
        motion_blur=True, shutter=0.14, bloom_strength=0.22, bloom_threshold=1.18, raytracing=True,
    )
    scene.frame_start = 1450
    scene.frame_end = 2225
    scene.view_settings.exposure = 0.05
    # Deep starfield midnight sky (Dorm 404 is fully enclosed with its own warm sun window & studio lights!)
    set_world_bg(scene, color='#030712', strength=0.35)

    col_env = ensure_collection('WorldEnv')
    col_char = ensure_collection('Characters')
    col_fx = ensure_collection('Effects')

    space = build_space_orbit_world(col_env, ox=-60.0)
    iss = build_iss_cupola_world(col_env, ox=-25.0)
    dorm = build_dorm_act1_world(col_env)  # Exact X=0.0 Dorm 404 matching Act 1 100%!

    xj = create_xiaojiu_v3('Xiaojiu', col=col_char)
    phone = create_hero_phone_v2('HeroPhone', col=col_char)
    astro = create_astronaut_npc('Astronaut', col=col_char)
    impact_fx = create_floor_impact_fx(col_fx)

    cam = make_camera('SceneCCam', lens=26.0, fstop=3.2, dof=False, col=col_env)
    cam.data.sensor_fit = 'VERTICAL'
    cam.data.sensor_height = 36.0
    scene.camera = cam

    zap_l = add_light('SceneCZapLight', 'POINT', energy=0.0, color='#38BDF8', loc=(-60, 0, 1.0), size=0.25, col=col_fx)
    zap_l.data.use_shadow = False

    def key_phone_world(f, loc, rot_deg):
        key_transform(phone['root'], f, loc=loc, rot=tuple(math.radians(a) for a in rot_deg))

    def key_zap(f, loc, energy, color=None):
        zap_l.location = Vector(loc)
        zap_l.keyframe_insert('location', frame=f)
        zap_l.data.energy = energy
        zap_l.data.keyframe_insert('energy', frame=f)
        if color is not None:
            rgba = hex_to_rgba(color, 1.0)
            zap_l.data.color = (rgba[0], rgba[1], rgba[2])
            zap_l.data.keyframe_insert('color', frame=f)

    # Initial states at f=1450
    set_leg_mode(xj, 'rigid', 1450)
    set_elec_arcs_vis(xj, True, 1450)
    set_phone_screen(phone, 's6', 1450)
    set_vis_tree(space['meteor'], False, 1450)
    set_vis_tree(iss['heart'], False, 1450)
    set_vis_tree(impact_fx['root'], False, 1450)
    # Position stunned Astronaut inside ISS Cupola facing +Y toward window!
    set_vis_tree(astro['root'], True, 1450)
    key_transform(astro['root'], 1450, loc=(-25.0, -1.25, 0.30), rot=(0, 0, math.pi))
    for side, sgn in (('L', 1), ('R', -1)):
        key_transform(astro['arms'][side]['shoulder'], 1450, rot=(math.radians(-62.0), math.radians(-sgn * 24.0), 0))
        key_transform(astro['arms'][side]['elbow'], 1450, rot=(math.radians(-35.0), 0, 0))

    # =========================================================================
    # S12a (f=1450..1549, X=-60): CURVED EARTH + PULSING GLOBAL TV-STATIC RINGS!
    # =========================================================================
    set_cam_key(cam, 1450, loc=(-60.0 + 0.6, -8.2, 2.2), look_at=(-60.0, 2.5, -0.4), lens=24.0)
    set_cam_key(cam, 1549, loc=(-60.0 + 0.2, -6.4, 1.6), look_at=(-60.0, 1.0, 0.4), lens=26.0)

    # S12b (f=1550..1650, X=-60): WEIGHTLESS SPACE 5G SWIPE CLOSE-UP (`f=1586`)!
    set_cam_key(cam, 1550, loc=(-60.0 + 0.38, -2.55, 1.15), look_at=(-60.0, 0.0, 0.96), lens=32.0)
    set_cam_key(cam, 1650, loc=(-60.0 - 0.35, -2.35, 1.10), look_at=(-60.0, 0.0, 0.98), lens=34.0)
    make_cam_step_cut(cam, 1550)

    # S12 (f=1450..1650): Astonished + Terrified in outer space ('我怎么飞到太空了?!'), yet thumb STILL compulsively swipes at f=1586!!
    set_face_v3(xj, 1450, mouth='uhoh_o', mouth_scale=(1.28, 1.0, 1.32), eye_scale=1.34, eye_squint_z=1.22, pupil_scale=0.38, gaze=(-0.014, -0.010), brow_L=(0.044, 0.28), brow_R=(0.044, -0.28), head_squash=(0.94, 0.94, 1.08), sweat=2, blush_scale=0.6)
    set_face_v3(xj, 1505, mouth='scream_huge', mouth_scale=(1.22, 1.0, 1.24), eye_scale=1.36, eye_squint_z=1.24, pupil_scale=0.34, gaze=(0.016, -0.016), brow_L=(0.046, 0.30), brow_R=(0.046, -0.30), head_squash=(0.92, 0.92, 1.12), sweat=2, blush_scale=0.5)
    set_face_v3(xj, 1550, mouth='uhoh_o', mouth_scale=(1.26, 1.0, 1.30), eye_scale=1.36, eye_squint_z=1.24, pupil_scale=0.36, gaze=(0.0, -0.022), brow_L=(0.045, 0.28), brow_R=(0.045, -0.28), head_squash=(0.94, 0.94, 1.08), sweat=2, blush_scale=0.6)
    set_face_v3(xj, 1580, mouth='grit_teeth', mouth_scale=(1.24, 1.0, 1.18), eye_scale=1.30, eye_squint_z=1.14, pupil_scale=0.44, gaze=(0.0, -0.020), brow_L=(0.038, 0.26), brow_R=(0.038, -0.26), head_squash=(1.02, 1.02, 0.98), sweat=2, blush_scale=0.7)
    set_face_v3(xj, 1592, mouth='scream_huge', mouth_scale=(1.32, 1.0, 1.34), eye_scale=1.38, eye_squint_z=1.24, pupil_scale=0.32, gaze=(0.0, -0.014), brow_L=(0.048, 0.30), brow_R=(0.048, -0.30), head_squash=(0.90, 0.90, 1.14), sweat=2, blush_scale=0.6)

    for f in range(1450, 1651):
        # Slowly rotate curved Earth & pulse the 3 global cyan TV-static radio rings!
        key_transform(space['earth_piv'], f, rot=(0, 0, math.radians((f - 1450) * 0.14)))
        for ri, rg in enumerate(space['static_rings']):
            ru = ((f - 1450) / 48.0 + ri / 3.0) % 1.0
            sc = 0.8 + 8.5 * ru
            key_transform(rg, f, scale=(sc, sc, 1.0))

        if f < 1550:
            u = (f - 1450) / 99.0
            # Xiaojiu drifts helplessly into orbit looking around in total panicked bewilderment!
            lx = -60.0 - 2.6 * (1.0 - u)
            lz = -1.6 + 2.3 * u
            shiver = math.sin(f * 3.2) * 3.0
            look_around = 22.0 * math.sin(u * 4.5)
            key_transform(xj['root'], f, loc=(lx, 0.0, lz), rot=(math.radians(14.0 * math.sin(u * 3.0)), math.radians(-18.0 + 22.0 * u), 0))
            apply_body_pose_v3(xj, {
                'pelvis_loc': (0, 0, 0.64), 'pelvis': (-6.0, shiver * 0.5, 0), 'torso': (8.0, 0, 0), 'chest': (6.0, 0, 0),
                'neck': (4.0, 0, look_around * 0.4), 'head': (8.0, shiver, look_around * 0.6),
                'shoulder_L': (-86.0 + 14.0 * math.sin(f * 0.45), -32.0, 0), 'elbow_L': (-38.0, 0, 0), 'hand_L': (10.0, 0, 0),
                'shoulder_R': (-68.0, -18.0, 0), 'elbow_R': (-55.0, 0, 18.0), 'hand_R': (10.0, 0, 0),
                'hip_L': (-14.0, -6.0, 0), 'knee_L': (16.0, 0, 0), 'foot_L': (18.0, 0, 0),
                'hip_R': (8.0, 6.0, 0), 'knee_R': (22.0, 0, 0), 'foot_R': (18.0, 0, 0),
            }, f)
            key_phone_world(f, (lx - 0.14, -0.48, lz + 1.00), (22.0, 0, 180.0))
            key_zap(f, (lx, -0.2, lz + 0.4), 130.0, '#38BDF8')
        else:
            u = (f - 1550) / 100.0
            # Weightless terrified floating spin — trembling left arm, darting terrified eyes, yet right thumb STILL swipes UP on exact f=1586!
            sw = math.sin(((f - 1582) / 10.0) * math.pi) if 1582 <= f <= 1592 else 0.0
            bob = 0.09 * math.sin(u * 2.5 * math.pi)
            tilt = 12.0 * math.sin(u * 2.0 * math.pi)
            shiver = math.sin(f * 3.5) * 3.5
            key_transform(xj['root'], f, loc=(-60.0 + 0.015 * shiver, 0.0, 0.25 + bob), rot=(math.radians(8.0 * math.cos(u * 3.0)), math.radians(tilt), 0))
            apply_body_pose_v3(xj, {
                'pelvis_loc': (0, 0, 0.64), 'pelvis': (-4.0, shiver * 0.4, 0), 'torso': (6.0, 0, 0), 'chest': (6.0, 0, 0),
                'neck': (4.0, 0, 8.0 * math.sin(u * 5.0)), 'head': (12.0, shiver, 12.0 * math.sin(u * 5.0)),
                # Left arm trembling nervously in zero-G panic while right hand grips glowing phone!
                'shoulder_L': (-78.0 + 10.0 * math.sin(f * 0.55), -26.0 + 6.0 * shiver, 0), 'elbow_L': (-52.0, 0, -14.0), 'hand_L': (12.0, 0, 0),
                'shoulder_R': (-72.0, -22.0, 0), 'elbow_R': (-58.0, 0, 22.0), 'hand_R': (12.0 - 18.0 * sw, 0, 0),
                'thumb_R': (-52.0 * sw, 0, 0),
                'hip_L': (-18.0 + 10.0 * math.sin(u * 4.0), -6.0, 0), 'knee_L': (24.0, 0, 0), 'foot_L': (20.0, 0, 0),
                'hip_R': (10.0 - 10.0 * math.sin(u * 4.0), 6.0, 0), 'knee_R': (28.0, 0, 0), 'foot_R': (20.0, 0, 0),
            }, f)
            key_phone_world(f, (-60.0 - 0.08, -0.45, 1.18 + bob), (20.0, tilt * 0.4, 180.0))
            key_zap(f, (-60.0, -0.25, 0.72 + bob), 220.0 if 1584 <= f <= 1598 else 110.0, '#38BDF8')

    # =========================================================================
    # S13a (f=1651..1671, SMASH 1, X=-25): INSIDE ISS CUPOLA — STUNNED ASTRONAUT!
    # =========================================================================
    set_cam_key(cam, 1650, loc=(-60.0 - 0.35, -2.35, 1.10), look_at=(-60.0, 0.0, 0.98), lens=34.0)
    # Camera right at window looking inward at Astronaut's shocked bubble-helmet face!
    set_cam_key(cam, 1651, loc=(-25.0 + 0.15, -0.18, 1.56), look_at=(-25.0, -1.25, 1.48), lens=28.0)
    set_cam_key(cam, 1671, loc=(-25.0 + 0.10, -0.34, 1.54), look_at=(-25.0, -1.25, 1.48), lens=33.0)
    make_cam_step_cut(cam, 1651)

    for f in range(1651, 1672):
        u = (f - 1651) / 20.0
        # Astronaut recoils backward in zero-G shock staring out window!
        key_transform(astro['root'], f, loc=(-25.0, -1.25 - 0.14 * u, 0.30 + 0.06 * math.sin(u * math.pi)), rot=(math.radians(-8.0 * u), 0, math.pi))
        key_transform(astro['head'], f, rot=(math.radians(-6.0), 0, math.radians(5.0 * math.sin(f * 0.9))))
        key_zap(f, (-25.0, 0.6, 1.4), 140.0, '#38BDF8')

    # =========================================================================
    # S13b (f=1672..1760, SMASH 2, X=-25): OUTSIDE ISS WINDOW — '顺手点个赞~' & OVERLOAD!
    # =========================================================================
    # Camera looks from inside ISS cupola straight OUT through window at Xiaojiu gliding past + Astronaut's shoulder in foreground!
    set_cam_key(cam, 1672, loc=(-25.0 + 0.45, -1.75, 1.52), look_at=(-25.0, 1.85, 1.42), lens=24.0)
    set_cam_key(cam, 1760, loc=(-25.0 + 0.25, -1.60, 1.50), look_at=(-25.0, 1.85, 1.42), lens=26.0)
    make_cam_step_cut(cam, 1672)

    set_vis_tree(iss['heart'], True, 1682)
    set_vis_tree(iss['heart'], False, 1742)
    set_face_v3(xj, 1672, mouth='smug_grin', eye_scale=1.05, eye_squint_z=0.78, pupil_scale=0.95, gaze=(0, 0.0), brow_L=(0.015, -0.05), brow_R=(0.015, 0.05), sweat=0, blush_scale=1.25)
    set_face_v3(xj, 1736, mouth='scream_huge', eye_scale=1.36, eye_squint_z=1.22, pupil_scale=0.35, brow_L=(0.045, 0.28), brow_R=(0.045, -0.28), sweat=2)

    for f in range(1672, 1761):
        u = (f - 1672) / 88.0
        # Move Astronaut slightly left-foreground so Xiaojiu outside window is crystal-clear center-stage!
        key_transform(astro['root'], f, loc=(-25.0 - 0.92, -0.95, 0.18), rot=(0, 0, math.radians(160.0)))
        # Xiaojiu glides horizontally past the ISS window facing -Y (straight into the cupola & camera!)
        xx = -25.0 - 0.85 + 1.55 * min(1.0, u * 1.15)
        xz = 0.62 + 0.14 * math.sin(u * 3.0 * math.pi)
        ov = max(0.0, (f - 1734) / 26.0)
        shake_x = 0.08 * math.sin(f * 3.5) * ov
        key_transform(xj['root'], f, loc=(xx + shake_x, 1.85, xz), rot=(0, math.radians(-12.0 + 24.0 * u), 0))
        wave = math.sin(f * 0.45) * 18.0
        apply_body_pose_v3(xj, {
            'pelvis_loc': (0, 0, 0.64), 'pelvis': (0, 0, 0), 'torso': (0, 0, 0), 'chest': (0, 0, 0),
            'neck': (0, 0, 0), 'head': (0, 0, 0),
            # Left hand waves cheerfully / taps the glowing 3D Red Heart!
            'shoulder_L': (-118.0, 24.0 + wave * 0.4, 0), 'elbow_L': (-22.0, 0, 0), 'hand_L': (0, 0, 0),
            'shoulder_R': (-66.0, -14.0, 0), 'elbow_R': (-48.0, 0, 0), 'hand_R': (0, 0, 0),
            'hip_L': (-8.0, -5.0, 0), 'knee_L': (14.0, 0, 0), 'foot_L': (18.0, 0, 0),
            'hip_R': (6.0, 5.0, 0), 'knee_R': (18.0, 0, 0), 'foot_R': (18.0, 0, 0),
        }, f)
        key_phone_world(f, (xx - 0.24, 1.48, xz + 1.02), (16.0, 0, 180.0))
        # Glowing 3D Red Heart pops right next to Xiaojiu's waving left hand ('顺手点个赞~')!
        if 1682 <= f <= 1741:
            hu = min(1.0, (f - 1682) / 10.0)
            hs = 0.1 + 1.05 * math.sin(hu * math.pi * 0.5) + 0.08 * math.sin(f * 0.5)
            key_transform(iss['heart'], f, loc=(xx - (-25.0) + 0.62, 1.55, xz + 1.48), rot=(0, 0, math.radians(12.0 * math.sin(f * 0.2))), scale=(hs, hs, hs))
        key_zap(f, (xx, 1.65, xz + 0.4), 380.0 if ov > 0 else 130.0, '#F97316' if ov > 0 else '#38BDF8')

    # =========================================================================
    # S13c (f=1761..1788, SMASH 3, X=-60): BLAZING RE-ENTRY METEOR DIVING TO EARTH!
    # =========================================================================
    set_cam_key(cam, 1760, loc=(-25.0 + 0.25, -1.60, 1.50), look_at=(-25.0, 1.85, 1.42), lens=26.0)
    set_cam_key(cam, 1761, loc=(-60.0 + 3.8, -7.2, 2.8), look_at=(-60.0, 1.5, 0.2), lens=24.0)
    set_cam_key(cam, 1788, loc=(-60.0 + 4.4, -7.8, 1.4), look_at=(-60.0, 2.5, -1.6), lens=24.0)
    make_cam_step_cut(cam, 1761)

    set_vis_tree(space['meteor'], True, 1761)
    set_vis_tree(space['meteor'], False, 1789)
    for rg in space['static_rings']:
        set_vis_tree(rg, False, 1761)
    for f in range(1761, 1789):
        u = (f - 1761) / 27.0
        mx = -2.2 + 4.8 * u
        my = -1.2 + 5.8 * u
        mz = 4.2 - 6.8 * u
        key_transform(space['meteor'], f, loc=(mx, my, mz), rot=(math.radians(-48.0), math.radians(28.0), 0), scale=(1.0 + 0.18 * math.sin(f * 2.5), 1.0 + 0.18 * math.sin(f * 2.5), 1.25))
        key_transform(xj['root'], f, loc=(-60.0 + mx, my, mz - 0.3), rot=(math.radians(180.0), 0, 0))
        key_phone_world(f, (-60.0 + mx, my - 0.2, mz - 0.1), (0, 0, 0))
        key_zap(f, (-60.0 + mx, my, mz), 520.0, '#F97316')

    # =========================================================================
    # S13d (f=1789..1875, SMASH 4, X=0): RETURN TO SUNNY DORM 404 — CRASH LANDING!
    # =========================================================================
    set_cam_key(cam, 1788, loc=(-60.0 + 4.4, -7.8, 1.4), look_at=(-60.0, 2.5, -1.6), lens=24.0)
    set_cam_key(cam, 1789, loc=(-0.22, -3.55, 1.25), look_at=(0.0, -0.95, 0.85), lens=25.0)
    set_cam_key(cam, 1875, loc=(-0.18, -3.40, 1.05), look_at=(0.0, -1.05, 0.65), lens=26.0)
    make_cam_step_cut(cam, 1789)

    set_vis_tree(impact_fx['root'], True, 1833)
    set_vis_tree(impact_fx['root'], False, 1852)
    set_face_v3(xj, 1789, mouth='scream_huge', eye_scale=1.3, eye_squint_z=1.18, pupil_scale=0.45, sweat=2)
    set_face_v3(xj, 1833, mouth='uhoh_o', squeeze_eyes=True, brow_L=(-0.01, -0.24), brow_R=(-0.01, 0.24), sweat=2)
    set_face_v3(xj, 1858, mouth='uhoh_o', squeeze_eyes=False, eye_scale=1.12, eye_squint_z=0.95, pupil_scale=0.80, brow_L=(0.02, 0.14), brow_R=(0.02, -0.14), sweat=1)

    for f in range(1789, 1876):
        if f < 1833:
            u = (f - 1789) / 44.0
            # Drops down from Dorm 404 ceiling straight onto center floor at Y=-1.10!
            dz = 2.75 * (1.0 - u * u) + 0.04
            key_transform(xj['root'], f, loc=(0.0, -1.10, dz), rot=(math.radians(360.0 * u), 0, 0))
            apply_body_pose_v3(xj, {
                'pelvis_loc': (0, 0, 0.64), 'pelvis': (15.0, 0, 0), 'torso': (12.0, 0, 0), 'chest': (0, 0, 0),
                'neck': (0, 0, 0), 'head': (0, 0, 0),
                'shoulder_L': (-130.0, 32.0, 0), 'elbow_L': (-25.0, 0, 0), 'hand_L': (0, 0, 0),
                'shoulder_R': (-130.0, -32.0, 0), 'elbow_R': (-25.0, 0, 0), 'hand_R': (0, 0, 0),
                'hip_L': (-25.0, -8.0, 0), 'knee_L': (40.0, 0, 0), 'foot_L': (15.0, 0, 0),
                'hip_R': (-25.0, 8.0, 0), 'knee_R': (40.0, 0, 0), 'foot_R': (15.0, 0, 0),
            }, f)
            key_phone_world(f, (-0.30, -1.45, max(0.012, dz + 0.35)), (90.0 + 180.0 * (1.0 - u), 0, 170.0))
            key_zap(f, (0.0, -1.10, dz + 0.3), 260.0, '#F97316')
        else:
            bu = min(1.0, (f - 1833) / 22.0)
            bounce = 0.24 * math.sin(bu * math.pi) * (1.0 - bu) if bu < 0.65 else 0.0
            key_transform(xj['root'], f, loc=(0.0, -1.10, bounce), rot=(0, 0, 0))
            # Sits dizzily on dorm floor with legs sticking straight out forward!
            apply_body_pose_v3(xj, {
                'pelvis_loc': (0, 0, 0.20), 'pelvis': (-6.0, 0, 0), 'torso': (10.0, 0, 0), 'chest': (4.0, 0, 0),
                'neck': (4.0, 0, 0), 'head': (10.0, 6.0 * math.sin(f * 0.4) * (1.0 - bu), 0),
                'shoulder_L': (-16.0, 32.0, 0), 'elbow_L': (-14.0, 0, 0), 'hand_L': (0, 0, 0),
                'shoulder_R': (-16.0, -32.0, 0), 'elbow_R': (-14.0, 0, 0), 'hand_R': (0, 0, 0),
                'hip_L': (-86.0, -12.0, 0), 'knee_L': (6.0, 0, 0), 'foot_L': (12.0, 0, 0),
                'hip_R': (-86.0, 12.0, 0), 'knee_R': (6.0, 0, 0), 'foot_R': (12.0, 0, 0),
            }, f)
            key_phone_world(f, (-0.32, -1.78, 0.012), (90.0, 0.0, 166.0))
            if f < 1852:
                iu = (f - 1833) / 18.0
                key_transform(impact_fx['root'], f, loc=(0.0, -1.10, 0.04), scale=(0.4 + 2.2 * iu, 0.4 + 2.2 * iu, 1.0))
            key_zap(f, (0.0, -1.10, 0.35), 220.0 * (1.0 - bu), '#38BDF8')

    # =========================================================================
    # S14 (f=1876..1950, SMASHES 5, 6, 7!, X=0): SNOW CLEARS -> JOYFUL JUMPS -> SETS PHONE DOWN!
    # =========================================================================
    # SMASH 5 (f=1876..1905): Crisp close-up on legs as TV-static snow vanishes to 0.0!!
    set_cam_key(cam, 1875, loc=(-0.18, -3.40, 1.05), look_at=(0.0, -1.05, 0.65), lens=26.0)
    set_cam_key(cam, 1876, loc=(0.15, -2.55, 0.45), look_at=(0.0, -1.10, 0.34), lens=36.0)
    set_cam_key(cam, 1905, loc=(0.08, -2.62, 0.46), look_at=(0.0, -1.10, 0.34), lens=35.0)
    make_cam_step_cut(cam, 1876)

    # SMASH 6 & 7 (f=1906..1950): Wide cheerful Dorm 404 shot — jumps twice joyfully & sets phone down!
    set_cam_key(cam, 1906, loc=(-0.22, -3.55, 1.08), look_at=(0.0, -1.10, 0.88), lens=25.0)
    set_cam_key(cam, 1950, loc=(-0.12, -3.45, 1.02), look_at=(0.0, -1.15, 0.82), lens=26.0)
    make_cam_step_cut(cam, 1906)

    set_elec_arcs_vis(xj, False, 1876)
    set_tv_static(xj, 0.0, 1876, seed_val=0.0)
    set_face_v3(xj, 1876, mouth='relief_smile', mouth_scale=(1.22, 1.0, 1.25), eye_scale=1.18, eye_squint_z=0.88, pupil_scale=1.08, brow_L=(0.025, -0.06), brow_R=(0.025, 0.06), sweat=0, blush_scale=1.35)
    key_zap(1876, (0.0, -1.10, 0.35), 0.0, '#38BDF8')

    for f in range(1876, 1951):
        if f < 1906:
            # Taps feet joyfully testing healthy normal legs!
            u = (f - 1876) / 29.0
            tap = math.sin(u * 4.0 * math.pi)
            key_transform(xj['root'], f, loc=(0.0, -1.10, 0.0), rot=(0, 0, 0))
            apply_body_pose_v3(xj, {
                'pelvis_loc': (0, 0, 0.64), 'pelvis': (0, 0, 0), 'torso': (6.0, 0, 0), 'chest': (0, 0, 0),
                'neck': (6.0, 0, 0), 'head': (14.0, 0, 0),
                'shoulder_L': (-22.0, 22.0, 0), 'elbow_L': (-32.0, 0, 0), 'hand_L': (0, 0, 0),
                'shoulder_R': (-22.0, -22.0, 0), 'elbow_R': (-32.0, 0, 0), 'hand_R': (0, 0, 0),
                'hip_L': (-18.0 * max(0.0, tap), -4.0, 0), 'knee_L': (28.0 * max(0.0, tap), 0, 0), 'foot_L': (0, 0, 0),
                'hip_R': (-18.0 * max(0.0, -tap), 4.0, 0), 'knee_R': (28.0 * max(0.0, -tap), 0, 0), 'foot_R': (0, 0, 0),
            }, f)
            key_phone_world(f, (0.0, -1.68, 0.012), (90.0, 0.0, 168.0))
        elif f < 1934:
            # Two triumphant Pixar joy jumps!
            ju = (f - 1906) / 28.0
            jmp = abs(math.sin(ju * 2.0 * math.pi))
            key_transform(xj['root'], f, loc=(0.0, -1.10, 0.36 * jmp), rot=(0, 0, 0))
            apply_body_pose_v3(xj, {
                'pelvis_loc': (0, 0, 0.64), 'pelvis': (0, 0, 0), 'torso': (-6.0 * jmp, 0, 0), 'chest': (-4.0 * jmp, 0, 0),
                'neck': (-4.0, 0, 0), 'head': (-8.0 * jmp, 0, 0),
                'shoulder_L': (-148.0, 32.0, 0), 'elbow_L': (-12.0, 0, 0), 'hand_L': (0, 0, 0),
                'shoulder_R': (-148.0, -32.0, 0), 'elbow_R': (-12.0, 0, 0), 'hand_R': (0, 0, 0),
                'hip_L': (-10.0 * jmp, -8.0, 0), 'knee_L': (26.0 * jmp, 0, 0), 'foot_L': (18.0 * jmp, 0, 0),
                'hip_R': (-10.0 * jmp, 8.0, 0), 'knee_R': (26.0 * jmp, 0, 0), 'foot_R': (18.0 * jmp, 0, 0),
            }, f)
            key_phone_world(f, (0.0, -1.68, 0.012), (90.0, 0.0, 168.0))
        else:
            # SMASH 7 (f=1934..1950): Proudly lands, crosses arms firmly ('再也不刷了!')
            key_transform(xj['root'], f, loc=(0.0, -1.10, 0.0), rot=(0, 0, 0))
            apply_body_pose_v3(xj, {
                'pelvis_loc': (0, 0, 0.64), 'pelvis': (0, 0, 0), 'torso': (-4.0, 0, 0), 'chest': (-4.0, 0, 0),
                'neck': (0, 0, 0), 'head': (-4.0, 0, 0),
                'shoulder_L': (-42.0, -34.0, 0), 'elbow_L': (-78.0, 0, -28.0), 'hand_L': (0, 0, 0),
                'shoulder_R': (-42.0, 34.0, 0), 'elbow_R': (-78.0, 0, 28.0), 'hand_R': (0, 0, 0),
                'hip_L': (0, -5.0, 0), 'knee_L': (0, 0, 0), 'foot_L': (0, 0, 0),
                'hip_R': (0, 5.0, 0), 'knee_R': (0, 0, 0), 'foot_R': (0, 0, 0),
            }, f)
            key_phone_world(f, (0.0, -1.68, 0.012), (90.0, 0.0, 168.0))

    # =========================================================================
    # S15 (f=1951..2076, 3.5s TIMPANI ROLL!): HITCHCOCK TEMPTATION PUSH-IN!
    # =========================================================================
    # Phone lights up with glowing orange-gold '下集更精彩!!' on f=1958!
    set_phone_screen(phone, 'next', 1958)
    set_cam_key(cam, 1951, loc=(-0.62, -3.28, 0.96), look_at=(-0.06, -1.30, 0.68), lens=25.0)
    set_cam_key(cam, 2020, loc=(-0.56, -2.92, 0.80), look_at=(-0.08, -1.42, 0.54), lens=29.0)
    set_cam_key(cam, 2076, loc=(-0.52, -2.68, 0.68), look_at=(-0.10, -1.52, 0.44), lens=33.0)

    # Expression progression during timpani tension: proud -> eye dart -> sweating conflict -> desperate trembling!
    set_face_v3(xj, 1951, mouth='smug_grin', eye_scale=1.04, eye_squint_z=0.78, pupil_scale=0.98, gaze=(0.0, 0.0), brow_L=(0.01, -0.05), brow_R=(0.01, 0.05), sweat=0, blush_scale=1.0)
    set_face_v3(xj, 1982, mouth='flat_dead', eye_scale=1.10, eye_squint_z=0.95, pupil_scale=0.86, gaze=(0.0, -0.022), brow_L=(0.02, 0.10), brow_R=(0.02, -0.10), sweat=1)
    set_face_v3(xj, 2018, mouth='uhoh_o', eye_scale=1.20, eye_squint_z=1.08, pupil_scale=0.68, gaze=(0.0, -0.026), brow_L=(0.032, 0.18), brow_R=(0.032, -0.18), sweat=2)
    set_face_v3(xj, 2052, mouth='grit_teeth', eye_scale=1.28, eye_squint_z=1.12, pupil_scale=0.52, gaze=(0.0, -0.026), brow_L=(0.038, 0.24), brow_R=(0.038, -0.24), sweat=2)

    for f in range(1951, 2077):
        u = (f - 1951) / 125.0
        # Phone glow pulses alluringly to tempt him!
        phone['glow'].data.energy = 10.0 + 16.0 * (0.5 + 0.5 * math.sin((f - 1951) * 0.28)) if f >= 1958 else 9.0
        phone['glow'].data.keyframe_insert('energy', frame=f)

        # Crouches progressively lower while keeping face crystal-clear to camera as treacherous right hand creeps down!
        crouch = max(0.0, (f - 1988) / 88.0)
        ce = crouch * crouch * (3.0 - 2.0 * crouch)
        tremble = math.sin(f * 3.4) * 5.0 * max(0.0, (f - 2015) / 61.0)

        key_transform(xj['root'], f, loc=(0.0, -1.12, 0.0), rot=(0, 0, 0))
        apply_body_pose_v3(xj, {
            'pelvis_loc': (0, 0, 0.64 - 0.26 * ce),
            'pelvis': (16.0 * ce, 0, 0),
            'torso': (-4.0 + 20.0 * ce, 0, 0),
            'chest': (-4.0 + 10.0 * ce, 0, 0),
            'neck': (8.0 * ce, 0, 0),
            'head': (-4.0 + 16.0 * min(1.0, u * 1.6), 0, 0),
            # Left arm tries to hold back, right arm breaks away & reaches right over the glowing screen!
            'shoulder_L': (-42.0 + 18.0 * ce, -34.0 + 50.0 * ce, 0), 'elbow_L': (-78.0 + 48.0 * ce, 0, -28.0 * (1.0 - ce)), 'hand_L': (0, 0, 0),
            'shoulder_R': (-42.0 - 50.0 * ce, 34.0 - 36.0 * ce + tremble, 0),
            'elbow_R': (-78.0 + 60.0 * ce, 0, 28.0 * (1.0 - ce)),
            'hand_R': (14.0 * ce + tremble, 0, 0),
            'thumb_R': (18.0 * ce, 0, 0),
            'hip_L': (-48.0 * ce, -6.0, 0), 'knee_L': (86.0 * ce, 0, 0), 'foot_L': (-36.0 * ce, 0, 0),
            'hip_R': (-48.0 * ce, 6.0, 0), 'knee_R': (86.0 * ce, 0, 0), 'foot_R': (-36.0 * ce, 0, 0),
        }, f)
        key_phone_world(f, (-0.18, -1.82, 0.012), (90.0, 0.0, 168.0))

    # =========================================================================
    # S16 (f=2077..2094, FINAL GRAND ORCHESTRA BANG!!, X=0): MACRO THUMB SWIPE!
    # =========================================================================
    set_cam_key(cam, 2076, loc=(-0.52, -2.68, 0.68), look_at=(-0.10, -1.52, 0.44), lens=33.0)
    # Razor-sharp low right-front macro shot angled down onto glowing phone screen & swiping hand (100% clear of head!)
    set_cam_key(cam, 2077, loc=(-0.74, -2.30, 0.34), look_at=(-0.18, -1.80, 0.04), lens=42.0, dof_dist=0.80, fstop=5.6)
    set_cam_key(cam, 2094, loc=(-0.68, -2.24, 0.32), look_at=(-0.18, -1.80, 0.04), lens=44.0, dof_dist=0.74, fstop=5.6)
    make_cam_step_cut(cam, 2077)

    set_phone_screen(phone, 's1', 2081)  # Screen flips to '×2' right after swipe!
    for f in range(2077, 2095):
        su = min(1.0, (f - 2077) / 8.0)
        swipe_arc = math.sin(su * math.pi)
        key_transform(xj['root'], f, loc=(0.0, -1.16, 0.0), rot=(0, 0, 0))
        apply_body_pose_v3(xj, {
            'pelvis_loc': (0, 0, 0.30), 'pelvis': (28.0, 0, 0), 'torso': (32.0, 0, 0), 'chest': (14.0, 0, 0),
            'neck': (6.0, 0, 0), 'head': (12.0, 0, 0),
            'shoulder_L': (-24.0, 18.0, 0), 'elbow_L': (-30.0, 0, 0), 'hand_L': (0, 0, 0),
            # Right hand reaches straight onto the glowing screen at (-0.18, -1.82, 0.04) and flicks UP!
            'shoulder_R': (-94.0 - 16.0 * swipe_arc, -4.0, 0),
            'elbow_R': (-12.0 - 12.0 * swipe_arc, 0, 0),
            'hand_R': (18.0 - 28.0 * swipe_arc, 0, 0),
            'thumb_R': (-58.0 * swipe_arc, 0, 0),
            'hip_L': (-58.0, -6.0, 0), 'knee_L': (102.0, 0, 0), 'foot_L': (-42.0, 0, 0),
            'hip_R': (-58.0, 6.0, 0), 'knee_R': (102.0, 0, 0), 'foot_R': (-42.0, 0, 0),
        }, f)
        key_phone_world(f, (-0.18, -1.82, 0.012), (90.0, 0.0, 168.0))
        key_zap(f, (-0.18, -1.82, 0.14), 28.0 if f <= 2084 else 10.0, '#38BDF8')

    # =========================================================================
    # S17 (f=2095..2225, TOTAL DEAD SILENCE!!, X=0): INSTANT SNOW -> FLOP -> MECHANICAL THUMB SWIPES!
    # =========================================================================
    set_cam_key(cam, 2094, loc=(-0.68, -2.24, 0.32), look_at=(-0.18, -1.80, 0.04), lens=44.0)
    # 3/4 slight side-front Dorm 404 comedy framing showing BOTH deadpan face + glowing phone + sparkling TV-static legs behind!
    set_cam_key(cam, 2095, loc=(-0.58, -3.45, 0.96), look_at=(-0.04, -1.18, 0.54), lens=25.0)
    set_cam_key(cam, 2225, loc=(-0.52, -3.30, 0.84), look_at=(-0.06, -1.26, 0.36), lens=26.5)
    make_cam_step_cut(cam, 2095)

    set_face_v3(xj, 2095, mouth='uhoh_o', eye_scale=1.22, eye_squint_z=1.10, pupil_scale=0.55, gaze=(0.0, 0.0), brow_L=(0.03, 0.20), brow_R=(0.03, -0.20), sweat=2)
    # f=2114 flop -> hollow deadpan acceptance staring straight ahead while thumb keeps scrolling!
    set_face_v3(xj, 2120, mouth='flat_dead', eye_scale=1.02, eye_squint_z=0.54, pupil_scale=0.88, gaze=(0.0, -0.016), brow_L=(-0.008, 0.0), brow_R=(-0.008, 0.0), sweat=1, blush_scale=0.4)

    # Legs SNAP instantly back to blinding TV-static snow + crackling arcs on exact f=2104 ('滋啦!')!
    set_elec_arcs_vis(xj, True, 2104)
    set_vis_tree(impact_fx['root'], True, 2114)
    set_vis_tree(impact_fx['root'], False, 2128)
    phone['glow'].data.energy = 11.5
    phone['glow'].data.keyframe_insert('energy', frame=2095)

    for f in range(2095, 2226):
        if f < 2112:
            # Awkwardly frozen upright -> instant leg static zap at f=2104!
            vib = math.sin(f * 4.5) * 4.0 if f >= 2104 else 0.0
            key_transform(xj['root'], f, loc=(0.0, -1.12, 0.0), rot=(0, math.radians(vib * 0.4), 0))
            apply_body_pose_v3(xj, {
                'pelvis_loc': (0, 0, 0.64), 'pelvis': (0, vib, 0), 'torso': (6.0, 0, 0), 'chest': (0, 0, 0),
                'neck': (0, 0, 0), 'head': (4.0, 0, 0),
                'shoulder_L': (-18.0, 20.0, 0), 'elbow_L': (-24.0, 0, 0), 'hand_L': (0, 0, 0),
                'shoulder_R': (-55.0, -12.0, 0), 'elbow_R': (-42.0, 0, 0), 'hand_R': (0, 0, 0),
                'hip_L': (0, -4.0, 0), 'knee_L': (0, 0, 0), 'foot_L': (0, 0, 0),
                'hip_R': (0, 4.0, 0), 'knee_R': (0, 0, 0), 'foot_R': (0, 0, 0),
            }, f)
            key_phone_world(f, (-0.18, -1.82, 0.012), (90.0, 0.0, 168.0))
            key_zap(f, (0.0, -1.12, 0.35), 140.0 if f >= 2104 else 0.0, '#38BDF8')
        else:
            # f=2112..2118: Instant comic FLOP straight onto belly/elbows on glossy Dorm 404 floor ('啪叽!')
            fu = min(1.0, (f - 2112) / 5.0)
            fe = fu * fu
            # 3 lonely quiet mechanical thumb swipes on exact f=2152, f=2176, f=2200!
            mech_sw = 0.0
            for sf in (2152, 2176, 2200):
                if sf <= f <= sf + 8:
                    mech_sw = math.sin(((f - sf) / 8.0) * math.pi)
            if f == 2154:
                set_phone_screen(phone, 's2', f)
            elif f == 2178:
                set_phone_screen(phone, 's3', f)
            elif f == 2202:
                set_phone_screen(phone, 's4', f)

            key_transform(xj['root'], f, loc=(0.0, -1.12, 0.0), rot=(0, 0, 0))
            apply_body_pose_v3(xj, {
                'pelvis_loc': (0, 0, 0.64 - 0.42 * fe),
                'pelvis': (82.0 * fe, 0, 0),
                'torso': (6.0, 0, 0),
                'chest': (-6.0 * fe, 0, 0),
                'neck': (-26.0 * fe, 0, 0),
                'head': (-38.0 * fe, 0, 0),  # chin resting near floor staring deadpan at glowing phone!
                'shoulder_L': (-95.0 * fe, 22.0, 0), 'elbow_L': (-38.0 * fe, 0, 0), 'hand_L': (0, 0, 0),
                'shoulder_R': (-104.0 * fe - 8.0 * mech_sw, -8.0, 0),
                'elbow_R': (-30.0 * fe - 10.0 * mech_sw, 0, 0),
                'hand_R': (10.0 * fe - 18.0 * mech_sw, 0, 0),
                'thumb_R': (-55.0 * mech_sw, 0, 0),
                'hip_L': (4.0 * fe, -7.0, 0), 'knee_L': (8.0 * fe, 0, 0), 'foot_L': (24.0 * fe, 0, 0),
                'hip_R': (4.0 * fe, 7.0, 0), 'knee_R': (8.0 * fe, 0, 0), 'foot_R': (24.0 * fe, 0, 0),
            }, f)
            key_phone_world(f, (-0.22, -1.98, 0.012), (90.0, 0.0, 168.0))
            if 2114 <= f <= 2127:
                iu = (f - 2114) / 13.0
                key_transform(impact_fx['root'], f, loc=(0.0, -1.35, 0.04), scale=(0.3 + 1.6 * iu, 0.3 + 1.6 * iu, 1.0))
            key_zap(f, (0.0, -0.82, 0.25), 95.0 if mech_sw > 0.1 else 45.0, '#38BDF8')

    # Animated 30fps TV-static snow + cyan arcs — EXPLICIT 0.0 during S14..S16 (f=1876..2103) so jeans stay 100% clean navy!
    for f in range(1450, 2226):
        is_numb = (f < 1876) or (f >= 2104)
        set_tv_static(xj, 1.0 if is_numb else 0.0, f, seed_val=float((f * 43) % 997) * 0.71 if is_numb else 0.0)
        if is_numb:
            for ai, arc in enumerate(xj['elec_arcs']):
                ang = (f * 0.75 + ai * 1.45) % (2.0 * math.pi)
                flick = 2.0 * (0.78 + 0.55 * ((f + ai * 3) % 2))
                key_transform(arc, f, rot=(0.45 * math.sin(ang), -0.45 * math.cos(ang), ang), scale=(flick, flick, flick))

    return scene


def main():
    aspect, proofs, f_start, f_end, samples = parse_args()
    out_dir = ROOT / 'frames' / f'full_{aspect}'
    proof_dir = ROOT / 'frames' / 'proofs_full'
    out_dir.mkdir(parents=True, exist_ok=True)
    proof_dir.mkdir(parents=True, exist_ok=True)

    scene = build_scene_c(aspect=aspect, samples=12 if proofs else samples)
    if proofs:
        for f in (1500, 1588, 1662, 1710, 1775, 1920, 2045, 2082, 2178):
            scene.frame_set(f)
            p = proof_dir / f'sceneC_{aspect}_f{f:04d}.png'
            scene.render.filepath = str(p)
            bpy.ops.render.render(write_still=True)
            print(f'PROOF: {p}')
    else:
        for f in range(f_start, f_end + 1):
            scene.frame_set(f)
            scene.render.filepath = str(out_dir / f'f_{f:04d}.png')
            bpy.ops.render.render(write_still=True)
            if (f - f_start) % 40 == 0:
                print(f'[SceneC {aspect}] Rendered f={f}/{f_end}', flush=True)


if __name__ == '__main__':
    main()
