"""Xiaojiu v3 Expressive Facial + Animated TV-Static Snow + Bendy Rubber Noodle Leg Rig!

Major Pixar-grade animation upgrades over v2:
1. TRUE FACIAL ACTING (not just joint rotations!):
   - Head Squash-and-Stretch controller (`head_squash`)
   - Independent Upper & Lower Eyelids (`lid_U`, `lid_D`) for real blinks, smug squints & pain squeezes
   - Moveable Gaze/Pupil pivots (`pupil_piv`) so eyes ACTUALLY dart down to phone/legs & shrink in terror!
   - Independent asymmetrical sculpted eyebrows (`brow_L`, `brow_R`)
   - 6 dynamic 3D mouths with animated jaw scale (`smug_grin`, `happy_open`, `uhoh_o`, `grit_teeth`, `scream_huge`, `relief_smile`)
   - Popping 3D sweat drops (`sweat_L`, `sweat_R`) & animated blush cheeks
2. VISUAL METAPHOR FOR NUMB LEGS:
   - Procedural animated Black-and-White TV Static Snow Shader (`StaticMix` 0->1, `StaticSeed` live per-frame!)
   - 3D crackling glowing cyan electric arcs dancing around both calves
   - Live 6-segment Bendy Rubber S-Curve Noodle Legs (`noodle_L`, `noodle_R`) for hilarious buckling & floor splits!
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


def _make_tv_static_pants_mat(name='XJ3_PantsTVStatic', base_hex='#1E293B'):
    """Procedural pants shader that seamlessly snaps from clean dark-navy jeans
    into animated high-frequency Black & White Analog TV Static Snow + faint cyan electric glow!"""
    mat = bpy.data.materials.new(name)
    nt = mat.node_tree
    nodes = nt.nodes
    links = nt.links
    bsdf = nodes.get('Principled BSDF')

    tc = nodes.new('ShaderNodeTexCoord')
    seed_val = nodes.new('ShaderNodeValue')
    seed_val.name = 'StaticSeed'
    seed_val.outputs[0].default_value = 0.0

    mix_val = nodes.new('ShaderNodeValue')
    mix_val.name = 'StaticMix'
    mix_val.outputs[0].default_value = 0.0

    comb = nodes.new('ShaderNodeCombineXYZ')
    links.new(seed_val.outputs[0], comb.inputs['X'])
    links.new(seed_val.outputs[0], comb.inputs['Z'])

    vadd = nodes.new('ShaderNodeVectorMath')
    vadd.operation = 'ADD'
    links.new(tc.outputs['Object'], vadd.inputs[0])
    links.new(comb.outputs['Vector'], vadd.inputs[1])

    # Crisp high-contrast analog TV Static Snow grain (ZERO pajama stripes!)
    noise = nodes.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value = 95.0
    noise.inputs['Detail'].default_value = 12.0
    noise.inputs['Roughness'].default_value = 0.92
    links.new(vadd.outputs['Vector'], noise.inputs['Vector'])

    ramp = nodes.new('ShaderNodeValToRGB')
    elts = ramp.color_ramp.elements
    elts[0].position = 0.44
    elts[0].color = (0.02, 0.03, 0.06, 1.0)
    elts[1].position = 0.56
    elts[1].color = (0.98, 0.99, 1.0, 1.0)
    e_cyan = ramp.color_ramp.elements.new(0.50)
    e_cyan.color = hex_to_rgba('#38BDF8', 1.0)
    links.new(noise.outputs['Fac'], ramp.inputs['Fac'])

    mix_col = nodes.new('ShaderNodeMix')
    mix_col.data_type = 'RGBA'
    mix_col.inputs['A'].default_value = hex_to_rgba(base_hex, 1.0)
    links.new(mix_val.outputs[0], mix_col.inputs['Factor'])
    links.new(ramp.outputs['Color'], mix_col.inputs['B'])
    links.new(mix_col.outputs['Result'], bsdf.inputs['Base Color'])

    # Emit crisp TV snow glow when StaticMix > 0!
    links.new(ramp.outputs['Color'], bsdf.inputs['Emission Color'])
    em_mul = nodes.new('ShaderNodeMath')
    em_mul.operation = 'MULTIPLY'
    em_mul.inputs[1].default_value = 1.25
    links.new(mix_val.outputs[0], em_mul.inputs[0])
    links.new(em_mul.outputs['Value'], bsdf.inputs['Emission Strength'])

    bsdf.inputs['Roughness'].default_value = 0.52
    return mat, mix_val, seed_val


def create_xiaojiu_v3(name='XiaojiuV3', col=None):
    """Build Xiaojiu v3 with full expressive facial rig, TV-static shader & bendy rubber noodle legs!"""
    p = name + '_'
    m_skin = make_mat(f'{p}skin', '#F6C9AA', roughness=0.48, sss=0.26, coat=0.06)
    m_hoodie = make_mat(f'{p}hoodie', '#0EA5E9', roughness=0.56, coat=0.06)
    m_trim = make_mat(f'{p}trim', '#38BDF8', roughness=0.50, coat=0.08)
    m_white = make_mat(f'{p}white', '#F8FAFC', roughness=0.45, coat=0.08)
    m_pants, static_mix_val, static_seed_val = _make_tv_static_pants_mat(f'{p}pants_tv', '#1E293B')
    m_shoe = make_mat(f'{p}shoe', '#0EA5E9', roughness=0.35, coat=0.22)
    m_hair = make_mat(f'{p}hair', '#151926', roughness=0.36, coat=0.28, coat_roughness=0.22)
    m_dark = make_mat(f'{p}dark', '#111827', roughness=0.28, coat=0.18)
    m_metal = make_mat(f'{p}metal', '#CBD5E1', roughness=0.22, metallic=0.88)
    m_led = make_mat(f'{p}led', '#38BDF8', roughness=0.2, emission='#38BDF8', emission_strength=3.2)
    m_eye_w = make_mat(f'{p}eye_w', '#FFFFFF', roughness=0.10, coat=0.65)
    m_iris = make_mat(f'{p}iris', '#0B1224', roughness=0.06, coat=0.90)
    m_glint = make_mat(f'{p}glint', '#FFFFFF', roughness=0.05, emission='#FFFFFF', emission_strength=1.6)
    m_blush = make_mat(f'{p}blush', '#FB7185', roughness=0.55, alpha=0.52)
    m_mouth_in = make_mat(f'{p}mouth_in', '#58101E', roughness=0.42)
    m_tongue = make_mat(f'{p}tongue', '#F472B6', roughness=0.30)
    m_sweat = make_mat(f'{p}sweat', '#38BDF8', roughness=0.10, coat=0.85, emission='#7DD3FC', emission_strength=0.65)
    m_arc = make_mat(f'{p}elec_arc', '#7DD3FC', roughness=0.10, emission='#38BDF8', emission_strength=9.5)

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

    # Signature Xiaojiu Headphones
    hp_grp = make_empty(f'{p}headphones', (0, 0.0, 0.475), parent=torso, col=col)
    make_torus_arc(f'{p}hp_band', 0.19, 0.024, -math.pi * 0.22, math.pi * 1.22, loc=(0, 0.01, 0.01), rot=(0.14, 0, 0), mat=m_dark, parent=hp_grp, col=col)
    for side, sx in (('L', 1), ('R', -1)):
        make_cylinder(f'{p}hp_hinge_{side}', 0.018, 0.018, 0.055, loc=(sx * 0.17, -0.10, -0.025), rot=(0.35, sx * 0.25, 0), mat=m_metal, parent=hp_grp, col=col)
        make_cylinder(f'{p}hp_cup_{side}', 0.068, 0.060, 0.055, bevel=0.018, loc=(sx * 0.16, -0.145, -0.055), rot=(math.pi * 0.42, 0, sx * 0.45), mat=m_dark, parent=hp_grp, col=col)
        make_torus_arc(f'{p}hp_led_{side}', 0.044, 0.008, 0, math.pi * 2.0, major_seg=20, loc=(sx * 0.165, -0.165, -0.058), rot=(math.pi * 0.42, 0, sx * 0.45), mat=m_led, parent=hp_grp, col=col)

    make_cylinder(f'{p}neck_mesh', 0.082, 0.076, 0.14, segments=16, loc=(0, 0, 0.02), mat=m_skin, parent=neck, col=col)

    # ===== ARMS WITH ARTICULATED THUMB =====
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

    # ===== DUAL LEG SYSTEM: A) STANDARD RIGID LEGS + B) 6-SEGMENT BENDY RUBBER NOODLE LEGS! =====
    rigid_grp = make_empty(f'{p}rigid_legs', (0, 0, 0), parent=pelvis, col=col)
    legs = {}
    elec_arcs = []
    for side, sx in (('L', 1), ('R', -1)):
        hp = make_empty(f'{p}hip_{side}', (sx * 0.135, 0.0, -0.04), parent=rigid_grp, col=col)
        make_sphere(f'{p}hip_cap_{side}', 0.095, loc=(0, 0, -0.01), mat=m_pants, parent=hp, col=col)
        make_rbox(f'{p}thigh_{side}', (0.19, 0.195, 0.27), bevel=0.068, loc=(0, 0, -0.135), mat=m_pants, parent=hp, col=col)
        kn = make_empty(f'{p}knee_{side}', (0, 0, -0.265), parent=hp, col=col)
        make_sphere(f'{p}kn_cap_{side}', 0.086, loc=(0, 0, 0), mat=m_pants, parent=kn, col=col)
        make_rbox(f'{p}shin_{side}', (0.175, 0.180, 0.255), bevel=0.064, loc=(0, 0, -0.125), taper_top=1.0, taper_bot=0.88, mat=m_pants, parent=kn, col=col)
        ft = make_empty(f'{p}foot_{side}', (0, 0, -0.245), parent=kn, col=col)
        make_rbox(f'{p}sole_{side}', (0.185, 0.285, 0.055), bevel=0.022, loc=(0, -0.042, -0.062), mat=m_white, parent=ft, col=col)
        make_rbox(f'{p}shoe_up_{side}', (0.172, 0.255, 0.082), bevel=0.036, loc=(0, -0.035, -0.018), taper_top=0.88, mat=m_shoe, parent=ft, col=col)
        make_rbox(f'{p}lace_{side}', (0.09, 0.075, 0.022), bevel=0.008, loc=(0, -0.095, 0.022), rot=(0.25, 0, 0), mat=m_white, parent=ft, col=col)

        # 3 Crackling Glowing Cyan Electric Bolts hugging each calf/knee!
        for ai in range(3):
            ang = ai * 2.1 + (0.6 if sx > 0 else 0.0)
            arc = make_empty(f'{p}arc_{side}_{ai}', (math.cos(ang) * 0.115, math.sin(ang) * 0.115, -0.05 - ai * 0.075), rot=(0.45, -0.35, ang), parent=kn, col=col)
            b1 = make_cylinder(f'{p}arc_a_{side}_{ai}', 0.011, 0.005, 0.12, loc=(0, 0, 0.04), rot=(0.35, 0.45, 0), mat=m_arc, parent=arc, col=col)
            b2 = make_cylinder(f'{p}arc_b_{side}_{ai}', 0.009, 0.003, 0.10, loc=(0.03, -0.02, -0.03), rot=(-0.45, -0.35, 0), mat=m_arc, parent=arc, col=col)
            b1.visible_shadow = False
            b2.visible_shadow = False
            elec_arcs.append(arc)

        legs[side] = {'hip': hp, 'knee': kn, 'foot': ft}

    # B) BENDY 6-SEGMENT RUBBER NOODLE LEGS (shown at f=198 when legs buckle into wet spaghetti!)
    noodle_grp = make_empty(f'{p}noodle_legs', (0, 0, 0), parent=pelvis, col=col)
    noodle_legs = {}
    for side, sx in (('L', 1), ('R', -1)):
        segs = []
        parent_seg = make_empty(f'{p}nood_hip_{side}', (sx * 0.135, 0.0, -0.04), parent=noodle_grp, col=col)
        segs.append(parent_seg)
        cur = parent_seg
        for si in range(6):
            rad = 0.086 - si * 0.005
            make_sphere(f'{p}nood_j_{side}_{si}', rad, mat=m_pants, parent=cur, col=col)
            make_capsule(f'{p}nood_c_{side}_{si}', rad * 0.94, 0.088, loc=(0, 0, -0.048), mat=m_pants, parent=cur, col=col)
            nxt = make_empty(f'{p}nood_s_{side}_{si+1}', (0, 0, -0.095), parent=cur, col=col)
            segs.append(nxt)
            cur = nxt
        # Sneaker attached to end of rubber noodle leg!
        nft = segs[-1]
        make_rbox(f'{p}nsole_{side}', (0.185, 0.285, 0.055), bevel=0.022, loc=(0, -0.042, -0.052), mat=m_white, parent=nft, col=col)
        make_rbox(f'{p}nshoe_{side}', (0.172, 0.255, 0.082), bevel=0.036, loc=(0, -0.035, -0.008), taper_top=0.88, mat=m_shoe, parent=nft, col=col)
        make_rbox(f'{p}nlace_{side}', (0.09, 0.075, 0.022), bevel=0.008, loc=(0, -0.095, 0.032), rot=(0.25, 0, 0), mat=m_white, parent=nft, col=col)
        # Sparks riding mid-noodle too!
        na = make_empty(f'{p}narc_{side}', (sx * 0.10, -0.08, 0.0), parent=segs[3], col=col)
        nb = make_cylinder(f'{p}narc_m_{side}', 0.012, 0.004, 0.16, rot=(0.5, 0.4, 0.2), mat=m_arc, parent=na, col=col)
        nb.visible_shadow = False
        elec_arcs.append(na)
        noodle_legs[side] = segs

    # ===== HEAD, SCULPTED HAIR & TRUE PIXAR-GRADE EXPRESSIVE FACE =====
    hz = 0.235
    make_rbox(f'{p}head_mesh', (0.54, 0.50, 0.47), bevel=0.165, segments=4, loc=(0, 0, hz), taper_top=0.96, taper_bot=1.02, mat=m_skin, parent=head_sq, col=col)
    for side, sx in (('L', 1), ('R', -1)):
        make_sphere(f'{p}ear_{side}', 0.068, scale=(0.55, 0.72, 0.95), loc=(sx * 0.272, 0.015, hz - 0.02), mat=m_skin, parent=head_sq, col=col)
    make_sphere(f'{p}nose', 0.032, scale=(1.15, 0.85, 0.90), loc=(0, -0.258, hz - 0.035), mat=m_skin, parent=head_sq, col=col)

    # Signature Xiaojiu Hair + Ahoge
    hair_grp = make_empty(f'{p}hair_grp', (0, 0, hz), parent=head_sq, col=col)
    make_rbox(f'{p}hair_crown', (0.575, 0.535, 0.25), bevel=0.12, segments=4, loc=(0, 0.025, 0.165), mat=m_hair, parent=hair_grp, col=col)
    make_rbox(f'{p}hair_back', (0.565, 0.24, 0.34), bevel=0.10, segments=3, loc=(0, 0.175, 0.015), mat=m_hair, parent=hair_grp, col=col)
    for side, sx in (('L', 1), ('R', -1)):
        make_rbox(f'{p}sideburn_{side}', (0.075, 0.16, 0.22), bevel=0.032, loc=(sx * 0.268, 0.04, 0.04), mat=m_hair, parent=hair_grp, col=col)
    make_rbox(f'{p}fringe_L', (0.30, 0.078, 0.118), bevel=0.035, loc=(-0.10, -0.212, 0.160), rot=(0.12, 0.12, 0.06), mat=m_hair, parent=hair_grp, col=col)
    make_rbox(f'{p}fringe_R', (0.24, 0.078, 0.112), bevel=0.035, loc=(0.15, -0.210, 0.156), rot=(0.12, -0.18, -0.08), mat=m_hair, parent=hair_grp, col=col)
    make_rbox(f'{p}fringe_center', (0.13, 0.065, 0.102), bevel=0.028, loc=(0.035, -0.224, 0.138), rot=(0.14, -0.20, -0.04), mat=m_hair, parent=hair_grp, col=col)
    make_torus_arc(f'{p}ahoge', 0.082, 0.022, -0.25, math.pi * 0.80, major_seg=14, loc=(0.02, -0.02, 0.282), rot=(math.pi * 0.45, 0.15, 0.35), mat=m_hair, parent=hair_grp, col=col)

    # ===== FLUSH PIXAR/POPMART EYES: SMOOTH SCALE-BLINK/SQUINT + MOVING PUPILS + ZERO PROTRUDING CHUNKS! =====
    face = {'eyes': {}, 'brows': {}, 'blush': {}, 'mouths': {}, 'fx': {}}
    for side, sx in (('L', 1), ('R', -1)):
        eye_grp = make_empty(f'{p}eye_grp_{side}', (sx * 0.116, -0.246, hz - 0.015), parent=head_sq, col=col)
        sclera = make_sphere(f'{p}sclera_{side}', 0.064, scale=(0.98, 0.34, 1.08), mat=m_eye_w, parent=eye_grp, col=col)
        # Sleek flush dark upper lash rim hugging top of eye (scales smoothly with eye_grp for blinks & squints!)
        make_torus_arc(
            f'{p}lash_{side}', major_r=0.062, minor_r=0.010,
            arc_start=math.pi * 0.16, arc_end=math.pi * 0.84, major_seg=14,
            loc=(0, -0.012, 0.004), rot=(math.pi / 2, 0, 0),
            mat=m_dark, parent=eye_grp, col=col,
        )
        # Dedicated gaze pivot so iris+catchlights ACTUALLY look left/right/up/down and shrink in shock!
        pupil_piv = make_empty(f'{p}pupil_piv_{side}', (0, -0.014, -0.002), parent=eye_grp, col=col)
        make_sphere(f'{p}iris_{side}', 0.044, scale=(0.95, 0.34, 1.06), mat=m_iris, parent=pupil_piv, col=col)
        make_sphere(f'{p}glint1_{side}', 0.014, scale=(1, 0.5, 1), loc=(-0.013, -0.013, 0.015), mat=m_glint, parent=pupil_piv, col=col)
        make_sphere(f'{p}glint2_{side}', 0.007, scale=(1, 0.5, 1), loc=(0.012, -0.012, -0.013), mat=m_glint, parent=pupil_piv, col=col)

        # Tight '><' squeeze arc for extreme pain/effort!
        sq_arc = make_empty(f'{p}sq_arc_{side}', (sx * 0.116, -0.262, hz - 0.015), parent=head_sq, col=col)
        make_capsule(f'{p}sq_a1_{side}', 0.011, 0.062, loc=(0, 0, 0.015), rot=(0, math.pi / 2 - sx * 0.42, 0), mat=m_dark, parent=sq_arc, col=col)
        make_capsule(f'{p}sq_a2_{side}', 0.011, 0.062, loc=(0, 0, -0.015), rot=(0, math.pi / 2 + sx * 0.42, 0), mat=m_dark, parent=sq_arc, col=col)

        # Smug happy curved '^ ^' squint arc (optional clean comic squint!)
        smug_arc = make_torus_arc(
            f'{p}smug_arc_{side}', major_r=0.052, minor_r=0.012,
            arc_start=math.pi * 0.15, arc_end=math.pi * 0.85, major_seg=14,
            loc=(sx * 0.116, -0.258, hz - 0.032), rot=(math.pi / 2, 0, 0),
            mat=m_dark, parent=head_sq, col=col,
        )

        face['eyes'][side] = {'grp': eye_grp, 'sclera': sclera, 'pupil': pupil_piv, 'sq_arc': sq_arc, 'smug_arc': smug_arc}

        brow = make_capsule(f'{p}brow_{side}', 0.016, 0.090, loc=(sx * 0.118, -0.260, hz + 0.078), rot=(0, math.pi / 2, 0), mat=m_hair, parent=head_sq, col=col)
        face['brows'][side] = brow

        # Flush soft rosy cheek blush (NEVER sticks out!)
        blush = make_sphere(f'{p}blush_{side}', 0.032, scale=(1.25, 0.14, 0.58), loc=(sx * 0.168, -0.244, hz - 0.078), mat=m_blush, parent=head_sq, col=col)
        face['blush'][side] = blush

    # ===== 6 DYNAMIC 3D MOUTHS (WITH JAW SCALE ANIMATION!) =====
    mz = hz - 0.122
    m_smug = make_torus_arc(f'{p}m_smug', 0.062, 0.013, math.pi * 1.12, math.pi * 1.88, major_seg=14, loc=(0.012, -0.252, mz + 0.036), rot=(math.pi / 2, 0.12, 0), mat=m_dark, parent=head_sq, col=col)

    m_happy = make_empty(f'{p}m_happy', (0, -0.250, mz - 0.002), parent=head_sq, col=col)
    make_rbox(f'{p}m_hap_c', (0.118, 0.024, 0.064), bevel=0.026, mat=m_mouth_in, parent=m_happy, col=col)
    make_rbox(f'{p}m_hap_t', (0.092, 0.020, 0.018), bevel=0.006, loc=(0, -0.005, 0.020), mat=m_white, parent=m_happy, col=col)
    make_sphere(f'{p}m_hap_tg', 0.026, scale=(1.2, 0.5, 0.6), loc=(0, -0.006, -0.016), mat=m_tongue, parent=m_happy, col=col)

    m_uhoh = make_empty(f'{p}m_uhoh', (0, -0.250, mz - 0.004), parent=head_sq, col=col)
    make_rbox(f'{p}m_uh_c', (0.058, 0.026, 0.068), bevel=0.025, mat=m_mouth_in, parent=m_uhoh, col=col)

    m_grit = make_empty(f'{p}m_grit', (0, -0.251, mz - 0.002), parent=head_sq, col=col)
    make_rbox(f'{p}m_gr_bg', (0.145, 0.024, 0.056), bevel=0.016, mat=m_dark, parent=m_grit, col=col)
    make_rbox(f'{p}m_gr_th', (0.124, 0.026, 0.038), bevel=0.010, loc=(0, -0.004, 0), mat=m_white, parent=m_grit, col=col)
    # Crisp vertical tooth seam lines for unmistakable clenched-teeth comedy read!
    for tx in (-0.038, 0.0, 0.038):
        make_rbox(f'{p}m_gr_ln_{tx}', (0.006, 0.012, 0.036), bevel=0.001, loc=(tx, -0.016, 0), mat=m_dark, parent=m_grit, col=col)

    m_scream = make_empty(f'{p}m_scream', (0, -0.250, mz - 0.018), parent=head_sq, col=col)
    make_rbox(f'{p}m_sc_cav', (0.175, 0.032, 0.132), bevel=0.044, mat=m_mouth_in, parent=m_scream, col=col)
    make_rbox(f'{p}m_sc_tup', (0.132, 0.026, 0.024), bevel=0.008, loc=(0, -0.006, 0.044), mat=m_white, parent=m_scream, col=col)
    make_rbox(f'{p}m_sc_tdn', (0.118, 0.024, 0.020), bevel=0.007, loc=(0, -0.006, -0.046), mat=m_white, parent=m_scream, col=col)
    make_sphere(f'{p}m_sc_tng', 0.042, scale=(1.25, 0.52, 0.72), loc=(0, -0.008, -0.022), mat=m_tongue, parent=m_scream, col=col)

    m_relief = make_torus_arc(f'{p}m_relief', 0.056, 0.012, math.pi * 1.15, math.pi * 1.85, major_seg=14, loc=(0, -0.252, mz + 0.028), rot=(math.pi / 2, -0.06, 0), mat=m_dark, parent=head_sq, col=col)

    face['mouths'] = {
        'smug_grin': m_smug,
        'happy_open': m_happy,
        'uhoh_o': m_uhoh,
        'grit_teeth': m_grit,
        'scream_huge': m_scream,
        'relief_smile': m_relief,
    }

    # Dual glossy popping sweat drops (left + right temples)
    sw_L = make_cylinder(f'{p}sweat_L', 0.028, 0.003, 0.092, loc=(0.225, -0.195, hz + 0.065), rot=(0, -0.22, 0), mat=m_sweat, parent=head_sq, col=col)
    sw_R = make_cylinder(f'{p}sweat_R', 0.026, 0.003, 0.088, loc=(-0.228, -0.195, hz + 0.055), rot=(0, 0.24, 0), mat=m_sweat, parent=head_sq, col=col)
    face['fx'] = {'sweat_L': sw_L, 'sweat_R': sw_R}

    rig = {
        'root': root, 'pelvis': pelvis, 'torso': torso, 'chest': chest,
        'neck': neck, 'head': head, 'head_squash': head_sq,
        'arms': arms, 'legs': legs, 'rigid_legs': rigid_grp,
        'noodle_legs_grp': noodle_grp, 'noodle_legs': noodle_legs,
        'elec_arcs': elec_arcs, 'static_mix': static_mix_val, 'static_seed': static_seed_val,
        'face': face,
    }
    set_leg_mode(rig, 'rigid', frame=0)
    set_tv_static(rig, 0.0, frame=0)
    set_elec_arcs_vis(rig, False, frame=0)
    return rig


def _vis_rec(obj, vis, frame=None):
    if frame is None:
        obj.hide_render = not vis
        obj.hide_viewport = not vis
    else:
        key_visible(obj, frame, vis)
    for ch in obj.children:
        _vis_rec(ch, vis, frame)


def set_leg_mode(rig, mode, frame=None):
    is_noodle = (mode == 'noodle')
    _vis_rec(rig['rigid_legs'], not is_noodle, frame)
    _vis_rec(rig['noodle_legs_grp'], is_noodle, frame)


def set_tv_static(rig, mix_0_to_1, frame=None, seed_val=None):
    rig['static_mix'].outputs[0].default_value = mix_0_to_1
    if frame is not None:
        rig['static_mix'].outputs[0].keyframe_insert('default_value', frame=frame)
    if seed_val is not None:
        rig['static_seed'].outputs[0].default_value = seed_val
        if frame is not None:
            rig['static_seed'].outputs[0].keyframe_insert('default_value', frame=frame)


def set_elec_arcs_vis(rig, vis, frame=None):
    for a in rig['elec_arcs']:
        _vis_rec(a, vis, frame)


def set_face_v3(
    rig,
    frame,
    mouth='smug_grin',
    mouth_scale=(1.0, 1.0, 1.0),
    eye_scale=1.0,
    eye_squint_z=1.0,         # 1.0=open, 0.52=smug half-squint, 0.08=blink, 1.35=bug-eyed shock!
    pupil_scale=1.0,
    gaze=(0.0, 0.0),          # (gx, gz) in local eye coords: gx=+left/-right, gz=+up/-down
    squeeze_eyes=False,       # True => tight '><' pain eyes!
    happy_arcs=False,         # True => cute '^ ^' laughing eyes!
    brow_L=(0.0, 0.0),        # (dz, tilt_rad)
    brow_R=(0.0, 0.0),
    head_squash=(1.0, 1.0, 1.0),
    sweat=0,                  # 0=none, 1=R drop, 2=both drops popping!
    blush_scale=1.0,
):
    """Full Pixar-style expressive facial keyframer (100% flush vinyl face — zero protruding eyelid chunks!)."""
    hz = 0.235
    face = rig['face']
    key_transform(rig['head_squash'], frame, scale=head_squash)

    show_open = (not squeeze_eyes) and (not happy_arcs)
    for side, sx in (('L', 1), ('R', -1)):
        e = face['eyes'][side]
        _vis_rec(e['grp'], show_open, frame)
        _vis_rec(e['sq_arc'], squeeze_eyes, frame)
        _vis_rec(e['smug_arc'], happy_arcs, frame)
        key_transform(e['grp'], frame, scale=(eye_scale, 1.0, eye_scale * eye_squint_z))
        key_transform(e['pupil'], frame, loc=(gaze[0], -0.014, -0.002 + gaze[1]), scale=(pupil_scale, 1.0, pupil_scale))

        bdz, btilt = brow_L if side == 'L' else brow_R
        key_transform(face['brows'][side], frame, loc=(sx * 0.118, -0.260, hz + 0.078 + bdz), rot=(0, math.pi / 2 + btilt, 0))
        key_transform(face['blush'][side], frame, scale=(blush_scale, 1.0, blush_scale))

    for mname, mobj in face['mouths'].items():
        _vis_rec(mobj, mname == mouth, frame)
        if mname == mouth:
            key_transform(mobj, frame, scale=mouth_scale)

    _vis_rec(face['fx']['sweat_R'], sweat >= 1, frame)
    _vis_rec(face['fx']['sweat_L'], sweat >= 2, frame)


def animate_blink(rig, f_blink, eye_sx=1.02, eye_sz=0.68):
    """Natural 5-frame Pixar eye-scale blink!"""
    for side in ('L', 'R'):
        eg = rig['face']['eyes'][side]['grp']
        key_transform(eg, f_blink - 2, scale=(eye_sx, 1.0, eye_sz))
        key_transform(eg, f_blink,     scale=(eye_sx * 1.04, 1.0, 0.08))
        key_transform(eg, f_blink + 3, scale=(eye_sx, 1.0, eye_sz))


def animate_noodle_legs(rig, f_start, f_end, mode='buckle_split'):
    """Animate 6-segment bendy rubber S-curve noodle legs buckling wildly & splitting onto floor!"""
    for f in range(f_start, f_end + 1):
        u = (f - f_start) / max(1.0, float(f_end - f_start))
        t = (f - f_start) / 30.0
        for side, sx in (('L', 1), ('R', -1)):
            segs = rig['noodle_legs'][side]
            if mode == 'buckle_split':
                # Rapid rubber spaghetti wave buckling outward into comical split!
                wob = math.sin(2.0 * math.pi * 5.2 * t + (0.0 if sx > 0 else 1.4)) * (1.0 - 0.55 * u)
                # Hip spreads outward as he drops into splits
                hip_y = sx * math.radians(22 + 52 * min(1.0, u * 1.45))
                hip_x = math.radians(15 + 22 * wob)
                key_transform(segs[0], f, rot=(hip_x, hip_y, sx * math.radians(18 * wob)))
                for si in range(1, 6):
                    # S-curve wave ripples down the rubber leg!
                    phase = si * 1.25 - t * 24.0
                    bend_x = math.radians((32.0 if si in (2, 3) else 22.0) * math.sin(phase) * (1.0 - 0.45 * u))
                    bend_y = sx * math.radians(26.0 * math.cos(phase) * (1.0 - 0.40 * u))
                    key_transform(segs[si], f, rot=(bend_x, bend_y, 0.0))
            elif mode == 'flat_twitch':
                # Sprawled forward-outward on glossy bathroom tile in comical TV-static noodle split!
                tw = math.sin(2.0 * math.pi * 8.5 * t + (0.0 if sx > 0 else 1.8)) * 0.25
                key_transform(segs[0], f, rot=(math.radians(-78), sx * math.radians(36), -sx * math.radians(28 + 10 * tw)))
                for si in range(1, 6):
                    s_bend = math.radians(22.0 * math.sin(si * 1.15 + t * 18.0) * (0.72 + 0.28 * tw))
                    key_transform(segs[si], f, rot=(s_bend * 0.45, sx * s_bend, 0.0))


def apply_body_pose_v3(rig, pose_dict, frame):
    """Apply clean body/limb Euler rotations (deg) + optional pelvis offset."""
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
