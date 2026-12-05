"""Pop Mart x Pixar Style Supporting Characters & Ghost Soul for EP04:
- Roommate (coral hoodie + glasses + yellow shower basin + towel!)
- Campus Track Runner (bright orange jersey + sporty white headband!)
- ISS Astronaut (white spacesuit + glossy tinted helmet visor + surprised Pixar face inside!)
- Translucent Glowing Cyan Ghost Soul of Xiaojiu (for the iconic '灵魂先去火星' launch shot!)
"""
import math
import bpy
from b_utils import (
    make_mat,
    make_empty,
    make_rbox,
    make_sphere,
    make_cylinder,
    make_capsule,
    make_torus_arc,
    key_transform,
)


def create_stylized_npc(name, hoodie_hex='#F97316', pants_hex='#334155', hair_hex='#451A03', shoe_hex='#EF4444', headband_hex=None, col=None):
    """Build clean expressive vinyl NPC matching Xiaojiu's exact studio proportions!"""
    p = name + '_'
    m_skin = make_mat(f'{p}skin', '#F5C4A1', roughness=0.48, sss=0.25, coat=0.06)
    m_top = make_mat(f'{p}top', hoodie_hex, roughness=0.52, coat=0.06)
    m_pants = make_mat(f'{p}pants', pants_hex, roughness=0.58)
    m_white = make_mat(f'{p}white', '#F8FAFC', roughness=0.42)
    m_shoe = make_mat(f'{p}shoe', shoe_hex, roughness=0.36, coat=0.20)
    m_hair = make_mat(f'{p}hair', hair_hex, roughness=0.38, coat=0.22)
    m_eye_w = make_mat(f'{p}eye_w', '#FFFFFF', roughness=0.10, coat=0.65)
    m_iris = make_mat(f'{p}iris', '#0F172A', roughness=0.06, coat=0.90)
    m_mouth = make_mat(f'{p}mouth', '#58101E', roughness=0.42)
    m_dark = make_mat(f'{p}dark', '#111827', roughness=0.28)
    m_blush = make_mat(f'{p}blush', '#FB7185', roughness=0.55, alpha=0.45)

    root = make_empty(f'{p}root', (0, 0, 0), col=col)
    pelvis = make_empty(f'{p}pelvis', (0, 0, 0.64), parent=root, col=col)
    torso = make_empty(f'{p}torso', (0, 0, 0.08), parent=pelvis, col=col)
    head = make_empty(f'{p}head', (0, 0, 0.56), parent=torso, col=col)

    make_rbox(f'{p}pelvis_m', (0.43, 0.29, 0.18), bevel=0.06, loc=(0, 0, -0.02), mat=m_pants, parent=pelvis, col=col)
    make_rbox(f'{p}tee_hem', (0.46, 0.31, 0.12), bevel=0.035, loc=(0, 0, 0.03), mat=m_white, parent=torso, col=col)
    make_rbox(f'{p}body_m', (0.48, 0.34, 0.44), bevel=0.095, loc=(0, 0, 0.24), taper_top=0.90, mat=m_top, parent=torso, col=col)
    make_cylinder(f'{p}neck_m', 0.08, 0.075, 0.12, loc=(0, 0, 0.50), mat=m_skin, parent=torso, col=col)

    arms = {}
    for side, sx in (('L', 1), ('R', -1)):
        sh = make_empty(f'{p}sh_{side}', (sx * 0.29, 0, 0.41), parent=torso, col=col)
        make_sphere(f'{p}shc_{side}', 0.086, mat=m_top, parent=sh, col=col)
        make_rbox(f'{p}ua_{side}', (0.16, 0.16, 0.24), bevel=0.06, loc=(0, 0, -0.12), mat=m_top, parent=sh, col=col)
        el = make_empty(f'{p}el_{side}', (0, 0, -0.23), parent=sh, col=col)
        make_rbox(f'{p}fa_{side}', (0.145, 0.145, 0.21), bevel=0.055, loc=(0, 0, -0.105), mat=m_top, parent=el, col=col)
        make_rbox(f'{p}hd_{side}', (0.11, 0.10, 0.12), bevel=0.045, loc=(0, 0, -0.24), mat=m_skin, parent=el, col=col)
        arms[side] = {'shoulder': sh, 'elbow': el}

    legs = {}
    for side, sx in (('L', 1), ('R', -1)):
        hp = make_empty(f'{p}hp_{side}', (sx * 0.132, 0, -0.04), parent=pelvis, col=col)
        make_rbox(f'{p}th_{side}', (0.185, 0.19, 0.265), bevel=0.065, loc=(0, 0, -0.13), mat=m_pants, parent=hp, col=col)
        kn = make_empty(f'{p}kn_{side}', (0, 0, -0.26), parent=hp, col=col)
        make_rbox(f'{p}shn_{side}', (0.17, 0.175, 0.25), bevel=0.06, loc=(0, 0, -0.125), mat=m_pants, parent=kn, col=col)
        make_rbox(f'{p}sl_{side}', (0.18, 0.275, 0.055), bevel=0.02, loc=(0, -0.04, -0.305), mat=m_white, parent=kn, col=col)
        make_rbox(f'{p}shu_{side}', (0.168, 0.245, 0.08), bevel=0.035, loc=(0, -0.03, -0.26), mat=m_shoe, parent=kn, col=col)
        legs[side] = {'hip': hp, 'knee': kn}

    hz = 0.23
    make_rbox(f'{p}head_m', (0.53, 0.49, 0.46), bevel=0.16, segments=4, loc=(0, 0, hz), mat=m_skin, parent=head, col=col)
    make_sphere(f'{p}nose', 0.030, loc=(0, -0.252, hz - 0.03), mat=m_skin, parent=head, col=col)
    make_rbox(f'{p}hair_c', (0.56, 0.52, 0.23), bevel=0.11, loc=(0, 0.02, hz + 0.16), mat=m_hair, parent=head, col=col)
    make_rbox(f'{p}hair_b', (0.55, 0.23, 0.32), bevel=0.09, loc=(0, 0.17, hz + 0.01), mat=m_hair, parent=head, col=col)
    if headband_hex:
        m_hb = make_mat(f'{p}hb', headband_hex, roughness=0.65)
        make_rbox(f'{p}headband', (0.555, 0.51, 0.068), bevel=0.02, loc=(0, 0.005, hz + 0.105), mat=m_hb, parent=head, col=col)

    # Big shocked Pixar eyes & jaw-drop mouth!
    pupils = []
    for side, sx in (('L', 1), ('R', -1)):
        eg = make_empty(f'{p}eg_{side}', (sx * 0.115, -0.242, hz - 0.01), parent=head, col=col)
        make_sphere(f'{p}sc_{side}', 0.068, scale=(1.0, 0.34, 1.12), mat=m_eye_w, parent=eg, col=col)
        pup = make_sphere(f'{p}ir_{side}', 0.032, scale=(1.0, 0.34, 1.05), loc=(0, -0.015, 0), mat=m_iris, parent=eg, col=col)
        pupils.append(pup)
        make_capsule(f'{p}br_{side}', 0.015, 0.085, loc=(sx * 0.115, -0.256, hz + 0.095), rot=(0, math.pi / 2 + sx * 0.22, 0), mat=m_hair, parent=head, col=col)
        make_sphere(f'{p}bl_{side}', 0.030, scale=(1.2, 0.14, 0.55), loc=(sx * 0.165, -0.24, hz - 0.075), mat=m_blush, parent=head, col=col)

    mouth = make_rbox(f'{p}mouth_o', (0.115, 0.028, 0.115), bevel=0.042, loc=(0, -0.248, hz - 0.125), mat=m_mouth, parent=head, col=col)
    return {'root': root, 'pelvis': pelvis, 'torso': torso, 'head': head, 'arms': arms, 'legs': legs, 'mouth': mouth, 'pupils': pupils}


def create_shower_basin(col=None):
    """Bright yellow dorm shower washbasin + folded pink towel + shampoo bottle!"""
    root = make_empty('ShowerBasin', (0, 0, 0), col=col)
    m_yel = make_mat('BasinYellow', '#FACC15', roughness=0.25, coat=0.45)
    m_pink = make_mat('BasinTowelPink', '#FB7185', roughness=0.82)
    m_btl = make_mat('BasinShampooBlue', '#38BDF8', roughness=0.25, coat=0.5)
    make_cylinder('BasinOuter', 0.23, 0.18, 0.13, segments=24, loc=(0, 0, 0.065), mat=m_yel, parent=root, col=col)
    make_rbox('BasinTowel', (0.20, 0.16, 0.06), bevel=0.025, loc=(-0.03, 0.02, 0.14), rot=(0.12, 0.08, 0.3), mat=m_pink, parent=root, col=col)
    make_cylinder('BasinBtl', 0.042, 0.038, 0.16, loc=(0.08, -0.02, 0.18), rot=(0.18, -0.12, 0), mat=m_btl, parent=root, col=col)
    return root


def create_astronaut_npc(name='Astronaut', col=None):
    """Cute Q-version Space Station Astronaut with round helmet & glowing face inside!"""
    npc = create_stylized_npc(name, hoodie_hex='#F8FAFC', pants_hex='#E2E8F0', hair_hex='#1E293B', shoe_hex='#94A3B8', col=col)
    m_glass = make_mat(f'{name}_visor', '#BAE6FD', roughness=0.06, coat=1.0, alpha=0.26)
    m_ring = make_mat(f'{name}_ring', '#EF4444', roughness=0.25, metallic=0.6)
    m_pack = make_mat(f'{name}_pack', '#CBD5E1', roughness=0.32, metallic=0.35)
    # Round clear bubble helmet around head!
    hel = make_sphere(f'{name}_helmet', 0.365, loc=(0, 0, 0.24), mat=m_glass, parent=npc['head'], col=col)
    hel.visible_shadow = False
    make_torus_arc(f'{name}_collar', 0.23, 0.032, 0, math.pi * 2, major_seg=24, loc=(0, 0, 0.48), mat=m_ring, parent=npc['torso'], col=col)
    make_rbox(f'{name}_backpack', (0.42, 0.20, 0.42), bevel=0.06, loc=(0, 0.24, 0.26), mat=m_pack, parent=npc['torso'], col=col)
    return npc


def create_xiaojiu_soul(name='XiaojiuSoul', col=None):
    """Translucent glowing cyan Pixar ghost soul of Xiaojiu floating out of his body!"""
    m_soul = make_mat(f'{name}_mat', '#7DD3FC', roughness=0.12, emission='#38BDF8', emission_strength=3.8, alpha=0.58)
    m_dark = make_mat(f'{name}_dark', '#FFFFFF', roughness=0.1, emission='#FFFFFF', emission_strength=6.5)
    root = make_empty(f'{name}_root', (0, 0, 0), col=col)
    # Ghostly tapered tail + hoodie torso + cute round head + shocked O mouth!
    make_cylinder(f'{name}_tail', 0.02, 0.22, 0.55, loc=(0, 0, 0.28), mat=m_soul, parent=root, col=col)
    make_rbox(f'{name}_body', (0.46, 0.32, 0.42), bevel=0.12, loc=(0, 0, 0.72), mat=m_soul, parent=root, col=col)
    make_rbox(f'{name}_head', (0.52, 0.48, 0.45), bevel=0.16, loc=(0, 0, 1.18), mat=m_soul, parent=root, col=col)
    for sx in (-1, 1):
        make_sphere(f'{name}_eye_{sx}', 0.055, scale=(1, 0.35, 1.1), loc=(sx * 0.11, -0.245, 1.18), mat=m_dark, parent=root, col=col)
        make_capsule(f'{name}_arm_{sx}', 0.072, 0.28, loc=(sx * 0.32, -0.06, 0.80), rot=(-0.6, sx * 0.35, 0), mat=m_soul, parent=root, col=col)
    make_sphere(f'{name}_mouth', 0.062, scale=(0.9, 0.35, 1.15), loc=(0, -0.245, 1.06), mat=m_dark, parent=root, col=col)
    for ch in root.children:
        ch.visible_shadow = False
    return root
