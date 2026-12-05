"""Xiaojiu v5 — Stylized Semi-Voxel Designer-Toy Rig ("微方体潮玩小九") for MC Real Physics Series!

Design balance requested by creator:
- Moves clearly away from v4's overly spherical/round head & sausage limbs into a cohesive
  rounded-cube / semi-voxel silhouette that belongs naturally inside a Minecraft world.
- Deliberately NOT pure 90-degree flat Steve cubes: preserves clean designer-toy edge bevels,
  chunky sculpted hair blocks, semi-voxel glowing headphones, and Xiaojiu's signature expressive
  3D Pixar/PopMart facial acting (rounded-square eyes with moving pupils, 6 3D mouths, eyebrows).
- Adds reusable MC survival states:
  * `skin_suffocate`: animated shader tint (healthy peach -> oxygen-starved purple-blue)
  * `swollen_hand_R`: toggleable oversized glossy-red cartoon swollen fist (tree-punching gag!)
  * `bandaid`: toggleable forehead cross band-aid (post-tree-crush!)
  * `prop_socket_L / R`: clean hand sockets for stick, cobblestone, torch, water bucket!
"""
import math
import bpy
import bmesh
from b_utils import (
    hex_to_rgba,
    link_obj,
    set_smooth,
    make_mat,
    make_empty,
    make_rbox,
    make_sphere,
    make_cylinder,
    key_transform,
    key_visible,
)


def _vis_rec(obj, vis, frame=None):
    if frame is None:
        obj.hide_render = not vis
        obj.hide_viewport = not vis
    else:
        key_visible(obj, frame, vis)
    for ch in obj.children:
        _vis_rec(ch, vis, frame)


def _make_skin_suffocate_mat(name='XJV5_Skin'):
    """Warm peach vinyl skin (#F6C9AA) with animatable SuffocateMix (0..1 -> purple-blue #9D84F5)."""
    mat = bpy.data.materials.new(name)
    nt = mat.node_tree
    nodes, links = nt.nodes, nt.links
    bsdf = nodes.get('Principled BSDF')

    suff = nodes.new('ShaderNodeValue')
    suff.name = 'SuffocateMix'
    suff.outputs[0].default_value = 0.0

    mix = nodes.new('ShaderNodeMix')
    mix.data_type = 'RGBA'
    mix.inputs['A'].default_value = hex_to_rgba('#F6C9AA', 1.0)
    mix.inputs['B'].default_value = hex_to_rgba('#8E76E8', 1.0)
    links.new(suff.outputs[0], mix.inputs['Factor'])
    links.new(mix.outputs['Result'], bsdf.inputs['Base Color'])

    bsdf.inputs['Roughness'].default_value = 0.44
    if 'Subsurface Weight' in bsdf.inputs:
        bsdf.inputs['Subsurface Weight'].default_value = 0.22
    if 'Coat Weight' in bsdf.inputs:
        bsdf.inputs['Coat Weight'].default_value = 0.08
    mat.diffuse_color = hex_to_rgba('#F6C9AA', 1.0)
    return mat, suff


def _make_hand_bruise_mat(name='XJV5_HandBruise'):
    """Warm peach vinyl skin with an animatable smooth-gradient red welt stripe across the top/knuckles
    of the right hand (`BruiseMix` 0..1) — clean stylized sore mark without balloon swelling!"""
    mat = bpy.data.materials.new(name)
    nt = mat.node_tree
    nodes, links = nt.nodes, nt.links
    bsdf = nodes.get('Principled BSDF')

    bruise_val = nodes.new('ShaderNodeValue')
    bruise_val.name = 'BruiseMix'
    bruise_val.outputs[0].default_value = 0.0

    # Use local Object coords of palm_R (size 0.140 x 0.134 x 0.145, centered at 0)
    tc = nodes.new('ShaderNodeTexCoord')
    sep = nodes.new('ShaderNodeSeparateXYZ')
    links.new(tc.outputs['Object'], sep.inputs['Vector'])

    # Clean horizontal red welt stripe right across the knuckle crest / top of the fist!
    # Wraps naturally across the -Y (back of hand) and -Z (knuckle crest) hitting surfaces,
    # centered along a crisp stripe band (Z = -0.028) that feathers smoothly into warm peach skin!
    sub_z = nodes.new('ShaderNodeMath')
    sub_z.operation = 'SUBTRACT'
    sub_z.inputs[1].default_value = -0.032
    links.new(sep.outputs['Z'], sub_z.inputs[0])

    abs_z = nodes.new('ShaderNodeMath')
    abs_z.operation = 'ABSOLUTE'
    links.new(sub_z.outputs['Value'], abs_z.inputs[0])

    # Smooth gradient falloff: crisp vivid red stripe core (0..0.012) -> soft feathered pink fade (0.012..0.052)
    mr_z = nodes.new('ShaderNodeMapRange')
    mr_z.interpolation_type = 'SMOOTHSTEP'
    mr_z.clamp = True
    mr_z.inputs['From Min'].default_value = 0.010
    mr_z.inputs['From Max'].default_value = 0.052
    mr_z.inputs['To Min'].default_value = 1.0
    mr_z.inputs['To Max'].default_value = 0.0
    links.new(abs_z.outputs['Value'], mr_z.inputs['Value'])

    # Allow stripe to wrap clearly across knuckle crest (-Z) AND back of hand (-Y), fading softly on inner palm (+Y)
    mr_y = nodes.new('ShaderNodeMapRange')
    mr_y.interpolation_type = 'SMOOTHSTEP'
    mr_y.clamp = True
    mr_y.inputs['From Min'].default_value = 0.008
    mr_y.inputs['From Max'].default_value = 0.058
    mr_y.inputs['To Min'].default_value = 1.0
    mr_y.inputs['To Max'].default_value = 0.0
    links.new(sep.outputs['Y'], mr_y.inputs['Value'])

    # Soft fade near left/right edges of hand so stripe looks organic and painted
    abs_x = nodes.new('ShaderNodeMath')
    abs_x.operation = 'ABSOLUTE'
    links.new(sep.outputs['X'], abs_x.inputs[0])
    mr_x = nodes.new('ShaderNodeMapRange')
    mr_x.interpolation_type = 'SMOOTHSTEP'
    mr_x.clamp = True
    mr_x.inputs['From Min'].default_value = 0.046
    mr_x.inputs['From Max'].default_value = 0.072
    mr_x.inputs['To Min'].default_value = 1.0
    mr_x.inputs['To Max'].default_value = 0.25
    links.new(abs_x.outputs['Value'], mr_x.inputs['Value'])

    mul1 = nodes.new('ShaderNodeMath')
    mul1.operation = 'MULTIPLY'
    links.new(mr_z.outputs['Result'], mul1.inputs[0])
    links.new(mr_y.outputs['Result'], mul1.inputs[1])

    mul2 = nodes.new('ShaderNodeMath')
    mul2.operation = 'MULTIPLY'
    links.new(mul1.outputs['Value'], mul2.inputs[0])
    links.new(mr_x.outputs['Result'], mul2.inputs[1])

    mul3 = nodes.new('ShaderNodeMath')
    mul3.operation = 'MULTIPLY'
    links.new(mul2.outputs['Value'], mul3.inputs[0])
    links.new(bruise_val.outputs[0], mul3.inputs[1])

    # Rich 3-stop gradient ramp: peach skin -> warm sore pink -> vivid red stripe core!
    ramp = nodes.new('ShaderNodeValToRGB')
    elts = ramp.color_ramp.elements
    elts[0].position = 0.0
    elts[0].color = hex_to_rgba('#F6C9AA', 1.0)
    elts[1].position = 0.88
    elts[1].color = hex_to_rgba('#DC2626', 1.0)
    e_mid = ramp.color_ramp.elements.new(0.42)
    e_mid.color = hex_to_rgba('#FB7185', 1.0)
    links.new(mul3.outputs['Value'], ramp.inputs['Fac'])
    links.new(ramp.outputs['Color'], bsdf.inputs['Base Color'])

    # Subtle sore red warmth emission at stripe core so it pops clearly on mobile screens
    bsdf.inputs['Emission Color'].default_value = hex_to_rgba('#EF4444', 1.0)
    em_mul = nodes.new('ShaderNodeMath')
    em_mul.operation = 'MULTIPLY'
    em_mul.inputs[1].default_value = 0.28
    links.new(mul3.outputs['Value'], em_mul.inputs[0])
    links.new(em_mul.outputs['Value'], bsdf.inputs['Emission Strength'])

    bsdf.inputs['Roughness'].default_value = 0.44
    if 'Subsurface Weight' in bsdf.inputs:
        bsdf.inputs['Subsurface Weight'].default_value = 0.22
    if 'Coat Weight' in bsdf.inputs:
        bsdf.inputs['Coat Weight'].default_value = 0.08
    mat.diffuse_color = hex_to_rgba('#F6C9AA', 1.0)
    return mat, bruise_val


def _make_tri_prism(name, width=0.092, height=0.082, depth=0.024, bevel=0.008, loc=(0, 0, 0), mat=None, parent=None, col=None):
    bm = bmesh.new()
    hw, hh, hd = width * 0.5, height * 0.5, depth * 0.5
    pts = [(-hw, hh * 0.88), (hw, hh * 0.88), (0.0, -hh * 1.12)]
    vf = [bm.verts.new((x, -hd, z)) for x, z in pts]
    vb = [bm.verts.new((x, hd, z)) for x, z in pts]
    bm.faces.new((vf[0], vf[1], vf[2]))
    bm.faces.new((vb[2], vb[1], vb[0]))
    for i in range(3):
        j = (i + 1) % 3
        bm.faces.new((vf[i], vb[i], vb[j], vf[j]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if bevel > 0.0005:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel, segments=2, profile=0.52, affect='EDGES', clamp_overlap=True)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc
    if mat is not None:
        obj.data.materials.append(mat)
    set_smooth(obj)
    link_obj(obj, col)
    if parent is not None:
        obj.parent = parent
    return obj


def create_xiaojiu_v5(name='XiaojiuV5', col=None):
    """Build stylized semi-voxel designer-toy Xiaojiu (~1.74m tall, 1:1 MC world scale)."""
    p = name + '_'
    m_skin, suff_val = _make_skin_suffocate_mat(f'{p}skin')
    m_hand_r, bruise_r_val = _make_hand_bruise_mat(f'{p}hand_r_bruise')
    m_swollen = make_mat(f'{p}swollen_red', '#EF4444', roughness=0.22, coat=0.45, emission='#DC2626', emission_strength=0.45)
    m_hoodie = make_mat(f'{p}hoodie', '#0EA5E9', roughness=0.50, coat=0.08)
    m_trim = make_mat(f'{p}trim', '#38BDF8', roughness=0.46, coat=0.10)
    m_white = make_mat(f'{p}white', '#F8FAFC', roughness=0.42, coat=0.08)
    m_pants = make_mat(f'{p}pants', '#1E293B', roughness=0.54)
    m_shoe = make_mat(f'{p}shoe', '#0EA5E9', roughness=0.32, coat=0.25)
    m_hair = make_mat(f'{p}hair', '#181E2E', roughness=0.48, coat=0.10, coat_roughness=0.30)
    m_dark = make_mat(f'{p}dark', '#111827', roughness=0.26, coat=0.20)
    m_metal = make_mat(f'{p}metal', '#CBD5E1', roughness=0.22, metallic=0.88)
    m_led = make_mat(f'{p}led', '#38BDF8', roughness=0.18, emission='#38BDF8', emission_strength=3.6)
    m_eye_w = make_mat(f'{p}eye_w', '#FFFFFF', roughness=0.08, coat=0.70)
    m_iris = make_mat(f'{p}iris', '#0B1224', roughness=0.05, coat=0.92)
    m_glint = make_mat(f'{p}glint', '#FFFFFF', roughness=0.05, emission='#FFFFFF', emission_strength=2.0)
    m_gold = make_mat(f'{p}gold_star', '#FACC15', roughness=0.15, emission='#FDE047', emission_strength=3.6)
    m_blush = make_mat(f'{p}blush', '#FB7185', roughness=0.52, alpha=0.52)
    m_mouth_in = make_mat(f'{p}mouth_in', '#58101E', roughness=0.42)
    m_tongue = make_mat(f'{p}tongue', '#F472B6', roughness=0.30)
    m_sweat = make_mat(f'{p}sweat', '#38BDF8', roughness=0.10, coat=0.85, emission='#7DD3FC', emission_strength=0.65)
    m_band = make_mat(f'{p}bandaid', '#FDE68A', roughness=0.55)
    m_band_pad = make_mat(f'{p}bandaid_pad', '#FFFBEB', roughness=0.62)

    # ===== CORE HIERARCHY (Feet bottom rests neatly at Z = 0.0!) =====
    root = make_empty(f'{p}root', (0, 0, 0), col=col)
    pelvis = make_empty(f'{p}pelvis', (0, 0, 0.65), parent=root, col=col)
    torso = make_empty(f'{p}torso', (0, 0, 0.08), parent=pelvis, col=col)
    chest = make_empty(f'{p}chest', (0, 0, 0.25), parent=torso, col=col)
    neck = make_empty(f'{p}neck', (0, 0, 0.24), parent=chest, col=col)
    head = make_empty(f'{p}head', (0, 0, 0.06), parent=neck, col=col)
    head_sq = make_empty(f'{p}head_squash', (0, 0, 0.0), parent=head, col=col)

    # ===== SEMI-VOXEL PELVIS & HOODIE TORSO =====
    make_rbox(f'{p}pelvis_mesh', (0.48, 0.30, 0.22), bevel=0.028, segments=3, loc=(0, 0, 0.01), mat=m_pants, parent=pelvis, col=col)
    make_rbox(f'{p}tee_hem', (0.51, 0.33, 0.11), bevel=0.018, segments=3, loc=(0, 0, 0.02), mat=m_white, parent=torso, col=col)
    make_rbox(
        f'{p}hoodie_body', (0.54, 0.35, 0.47),
        bevel=0.044, segments=3, loc=(0, 0, 0.245),
        taper_top=0.94, taper_bot=1.02, mat=m_hoodie, parent=torso, col=col,
    )
    # Boxy kangaroo pocket + crisp beveled drawstrings
    make_rbox(f'{p}pocket', (0.34, 0.068, 0.155), bevel=0.016, segments=2, loc=(0, -0.175, 0.145), taper_top=0.88, mat=m_trim, parent=torso, col=col)
    for sx in (-0.072, 0.072):
        make_rbox(f'{p}string_{sx}', (0.020, 0.020, 0.145), bevel=0.006, segments=2, loc=(sx, -0.182, 0.365), rot=(0.05, 0, 0), mat=m_white, parent=torso, col=col)
        make_rbox(f'{p}aglet_{sx}', (0.024, 0.024, 0.032), bevel=0.005, segments=2, loc=(sx, -0.186, 0.285), mat=m_metal, parent=torso, col=col)
    # Folded blocky hood behind neck + collar rim
    make_rbox(f'{p}hood_back', (0.40, 0.17, 0.16), bevel=0.032, segments=3, loc=(0, 0.16, 0.455), rot=(0.20, 0, 0), mat=m_hoodie, parent=torso, col=col)
    make_rbox(f'{p}hood_rim', (0.38, 0.28, 0.068), bevel=0.020, segments=2, loc=(0, 0.02, 0.472), mat=m_trim, parent=torso, col=col)

    # ===== SIGNATURE SEMI-VOXEL NECK HEADPHONES (Squared-Beveled Earcups!) =====
    hp_grp = make_empty(f'{p}headphones', (0, 0.0, 0.48), parent=torso, col=col)
    # Chunky 3-piece beveled neckband wrapping cleanly around collar
    make_rbox(f'{p}hp_band_back', (0.36, 0.048, 0.042), bevel=0.014, segments=2, loc=(0, 0.155, 0.012), mat=m_dark, parent=hp_grp, col=col)
    for side, sx in (('L', 1), ('R', -1)):
        make_rbox(f'{p}hp_band_{side}', (0.046, 0.26, 0.042), bevel=0.014, segments=2, loc=(sx * 0.178, 0.035, 0.002), rot=(0.12, 0, sx * 0.08), mat=m_dark, parent=hp_grp, col=col)
        make_rbox(f'{p}hp_hinge_{side}', (0.034, 0.040, 0.056), bevel=0.008, segments=2, loc=(sx * 0.178, -0.115, -0.028), rot=(0.30, 0, sx * 0.18), mat=m_metal, parent=hp_grp, col=col)
        # Rounded-square earcup + glowing cyan square LED frame!
        cup = make_empty(f'{p}hp_cup_piv_{side}', (sx * 0.172, -0.168, -0.062), rot=(0.25, 0, sx * 0.36), parent=hp_grp, col=col)
        make_rbox(f'{p}hp_cup_{side}', (0.112, 0.068, 0.118), bevel=0.024, segments=3, mat=m_dark, parent=cup, col=col)
        make_rbox(f'{p}hp_led_{side}', (0.074, 0.016, 0.078), bevel=0.014, segments=2, loc=(0, -0.032, 0), mat=m_led, parent=cup, col=col)
        make_rbox(f'{p}hp_core_{side}', (0.048, 0.020, 0.052), bevel=0.010, segments=2, loc=(0, -0.034, 0), mat=m_dark, parent=cup, col=col)

    # Boxy beveled neck
    make_rbox(f'{p}neck_mesh', (0.165, 0.165, 0.12), bevel=0.032, segments=2, loc=(0, 0, 0.015), mat=m_skin, parent=neck, col=col)

    # ===== SEMI-VOXEL ARMS + TOGGLEABLE SWOLLEN RIGHT FIST =====
    arms = {}
    swollen_hand_R = None
    normal_hand_R_parts = []
    for side, sx in (('L', 1), ('R', -1)):
        sh = make_empty(f'{p}shoulder_{side}', (sx * 0.355, 0.0, 0.195), parent=chest, col=col)
        make_rbox(f'{p}sh_cap_{side}', (0.172, 0.172, 0.135), bevel=0.036, segments=2, loc=(0, 0, -0.015), mat=m_hoodie, parent=sh, col=col)
        make_rbox(f'{p}uarm_{side}', (0.176, 0.176, 0.25), bevel=0.028, segments=3, loc=(0, 0, -0.125), mat=m_hoodie, parent=sh, col=col)

        el = make_empty(f'{p}elbow_{side}', (0, 0, -0.24), parent=sh, col=col)
        make_rbox(f'{p}el_cap_{side}', (0.156, 0.156, 0.12), bevel=0.034, segments=2, loc=(0, 0, 0), mat=m_hoodie, parent=el, col=col)
        make_rbox(f'{p}farm_{side}', (0.164, 0.164, 0.22), bevel=0.026, segments=3, loc=(0, 0, -0.105), taper_top=1.0, taper_bot=0.92, mat=m_hoodie, parent=el, col=col)
        make_rbox(f'{p}cuff_{side}', (0.158, 0.158, 0.048), bevel=0.014, segments=2, loc=(0, 0, -0.208), mat=m_white, parent=el, col=col)

        hd = make_empty(f'{p}hand_{side}', (0, 0, -0.24), parent=el, col=col)
        palm_mat = m_hand_r if side == 'R' else m_skin
        palm = make_rbox(f'{p}palm_{side}', (0.140, 0.134, 0.145), bevel=0.026, segments=3, loc=(0, 0, -0.062), mat=palm_mat, parent=hd, col=col)
        thumb = make_empty(f'{p}thumb_piv_{side}', (-sx * 0.062, -0.032, -0.034), parent=hd, col=col)
        th_m = make_rbox(f'{p}thumb_{side}', (0.048, 0.052, 0.072), bevel=0.014, segments=2, loc=(0, -0.012, -0.020), rot=(0.35, sx * 0.35, 0), mat=m_skin, parent=thumb, col=col)
        prop_socket = make_empty(f'{p}prop_socket_{side}', (0, -0.055, -0.085), parent=hd, col=col)

        if side == 'R':
            normal_hand_R_parts = [palm, th_m]
            swollen_hand_R = make_empty(f'{p}swollen_hand_R', (0, 0, -0.09), parent=hd, col=col)
            make_rbox(f'{p}sw_fist', (0.31, 0.30, 0.32), bevel=0.072, segments=3, loc=(0, 0, -0.04), mat=m_swollen, parent=swollen_hand_R, col=col)
            make_rbox(f'{p}sw_thumb', (0.11, 0.11, 0.13), bevel=0.032, segments=2, loc=(0.14, -0.06, 0.02), rot=(0.3, -0.4, 0), mat=m_swollen, parent=swollen_hand_R, col=col)
            _vis_rec(swollen_hand_R, False)

        arms[side] = {'shoulder': sh, 'elbow': el, 'hand': hd, 'thumb': thumb, 'prop_socket': prop_socket}

    # ===== SEMI-VOXEL LEGS & CHUNKY SNEAKERS =====
    legs = {}
    for side, sx in (('L', 1), ('R', -1)):
        hp = make_empty(f'{p}hip_{side}', (sx * 0.135, 0.0, -0.04), parent=pelvis, col=col)
        make_rbox(f'{p}hip_cap_{side}', (0.195, 0.20, 0.13), bevel=0.038, segments=2, loc=(0, 0, -0.01), mat=m_pants, parent=hp, col=col)
        make_rbox(f'{p}thigh_{side}', (0.205, 0.210, 0.275), bevel=0.030, segments=3, loc=(0, 0, -0.14), mat=m_pants, parent=hp, col=col)

        kn = make_empty(f'{p}knee_{side}', (0, 0, -0.27), parent=hp, col=col)
        make_rbox(f'{p}kn_cap_{side}', (0.182, 0.186, 0.12), bevel=0.034, segments=2, loc=(0, 0, 0), mat=m_pants, parent=kn, col=col)
        make_rbox(f'{p}shin_{side}', (0.192, 0.196, 0.255), bevel=0.028, segments=3, loc=(0, 0, -0.125), taper_top=1.0, taper_bot=0.92, mat=m_pants, parent=kn, col=col)

        ft = make_empty(f'{p}foot_{side}', (0, 0, -0.25), parent=kn, col=col)
        make_rbox(f'{p}sole_{side}', (0.205, 0.295, 0.058), bevel=0.016, segments=2, loc=(0, -0.042, -0.062), mat=m_white, parent=ft, col=col)
        make_rbox(f'{p}shoe_up_{side}', (0.192, 0.268, 0.088), bevel=0.022, segments=3, loc=(0, -0.034, -0.014), taper_top=0.90, mat=m_shoe, parent=ft, col=col)
        make_rbox(f'{p}lace_{side}', (0.105, 0.072, 0.022), bevel=0.006, segments=2, loc=(0, -0.098, 0.028), rot=(0.22, 0, 0), mat=m_white, parent=ft, col=col)
        legs[side] = {'hip': hp, 'knee': kn, 'foot': ft}

    # ===== SEMI-VOXEL HEAD, CHUNKY BLOCKY HAIR & EXPRESSIVE 3D FACE =====
    hz = 0.275
    # Crisp rounded-cube head: clearly squarish-blocky, softly beveled like a vinyl designer toy!
    make_rbox(
        f'{p}head_mesh', (0.58, 0.54, 0.54),
        bevel=0.072, segments=3, loc=(0, 0, hz),
        taper_top=0.985, taper_bot=1.015, mat=m_skin, parent=head_sq, col=col,
    )
    # Chunky rounded-square ears + tiny cute rounded-box nose
    for side, sx in (('L', 1), ('R', -1)):
        make_rbox(f'{p}ear_{side}', (0.062, 0.096, 0.126), bevel=0.022, segments=2, loc=(sx * 0.302, 0.01, hz - 0.025), mat=m_skin, parent=head_sq, col=col)
    make_rbox(f'{p}nose', (0.056, 0.046, 0.046), bevel=0.016, segments=2, loc=(0, -0.276, hz - 0.038), mat=m_skin, parent=head_sq, col=col)

    # Chunky Sculpted Semi-Voxel Hair + Stylized Blocky Ahoge
    hair_grp = make_empty(f'{p}hair_grp', (0, 0, hz), parent=head_sq, col=col)
    make_rbox(f'{p}hair_crown', (0.630, 0.595, 0.225), bevel=0.046, segments=3, loc=(0, 0.018, 0.200), mat=m_hair, parent=hair_grp, col=col)
    make_rbox(f'{p}hair_top_layer', (0.545, 0.505, 0.085), bevel=0.026, segments=2, loc=(0, 0.015, 0.305), mat=m_hair, parent=hair_grp, col=col)
    make_rbox(f'{p}hair_back', (0.620, 0.205, 0.395), bevel=0.036, segments=3, loc=(0, 0.215, 0.025), mat=m_hair, parent=hair_grp, col=col)
    for side, sx in (('L', 1), ('R', -1)):
        make_rbox(f'{p}sideburn_{side}', (0.072, 0.165, 0.255), bevel=0.018, segments=2, loc=(sx * 0.295, 0.035, 0.055), mat=m_hair, parent=hair_grp, col=col)
    # 4 crisp chunky beveled bangs blocks (clean LEGO/PopMart anime-youth framing!)
    make_rbox(f'{p}fringe_L1', (0.22, 0.076, 0.135), bevel=0.020, segments=2, loc=(-0.185, -0.260, 0.175), rot=(0.08, 0.10, 0.04), mat=m_hair, parent=hair_grp, col=col)
    make_rbox(f'{p}fringe_L2', (0.14, 0.074, 0.115), bevel=0.018, segments=2, loc=(-0.035, -0.268, 0.185), rot=(0.08, 0.14, 0.02), mat=m_hair, parent=hair_grp, col=col)
    make_rbox(f'{p}fringe_C', (0.13, 0.074, 0.125), bevel=0.018, segments=2, loc=(0.085, -0.268, 0.172), rot=(0.08, -0.16, -0.02), mat=m_hair, parent=hair_grp, col=col)
    make_rbox(f'{p}fringe_R', (0.19, 0.076, 0.132), bevel=0.020, segments=2, loc=(0.205, -0.258, 0.175), rot=(0.08, -0.10, -0.04), mat=m_hair, parent=hair_grp, col=col)
    # Cute chunky beveled double-block ahoge (呆毛)
    make_rbox(f'{p}ahoge_1', (0.068, 0.068, 0.115), bevel=0.018, segments=2, loc=(0.025, -0.01, 0.365), rot=(0.18, -0.28, 0.12), mat=m_hair, parent=hair_grp, col=col)
    make_rbox(f'{p}ahoge_2', (0.056, 0.056, 0.095), bevel=0.016, segments=2, loc=(0.072, -0.025, 0.425), rot=(0.25, -0.78, 0.18), mat=m_hair, parent=hair_grp, col=col)

    # Toggleable Forehead Cross Band-Aid (post 4-ton tree crush!)
    bandaid = make_empty(f'{p}bandaid', (-0.135, -0.278, hz + 0.088), rot=(0.0, 0.18, 0.0), parent=head_sq, col=col)
    make_rbox(f'{p}ba_s1', (0.125, 0.012, 0.042), bevel=0.004, segments=2, rot=(0, 0.35, 0), mat=m_band, parent=bandaid, col=col)
    make_rbox(f'{p}ba_s2', (0.125, 0.012, 0.042), bevel=0.004, segments=2, rot=(0, -0.35, 0), mat=m_band, parent=bandaid, col=col)
    make_rbox(f'{p}ba_pad', (0.044, 0.015, 0.044), bevel=0.004, segments=2, mat=m_band_pad, parent=bandaid, col=col)
    _vis_rec(bandaid, False)

    # ===== EXPRESSIVE SEMI-VOXEL 3D EYES (Squircle Pixar-meets-Cubie!) =====
    face = {'eyes': {}, 'brows': {}, 'blush': {}, 'mouths': {}, 'fx': {}}
    face_y = -0.268  # front face plane of 0.54-deep head (half = 0.27)
    for side, sx in (('L', 1), ('R', -1)):
        eye_grp = make_empty(f'{p}eye_grp_{side}', (sx * 0.128, face_y, hz - 0.014), parent=head_sq, col=col)
        # Squircle glossy sclera!
        sclera = make_rbox(f'{p}sclera_{side}', (0.132, 0.036, 0.148), bevel=0.040, segments=3, mat=m_eye_w, parent=eye_grp, col=col)
        # Crisp beveled dark upper lash bar
        make_rbox(f'{p}lash_{side}', (0.142, 0.028, 0.026), bevel=0.008, segments=2, loc=(0, -0.010, 0.070), mat=m_dark, parent=eye_grp, col=col)

        pupil_piv = make_empty(f'{p}pupil_piv_{side}', (0, -0.015, -0.004), parent=eye_grp, col=col)
        make_rbox(f'{p}iris_{side}', (0.088, 0.026, 0.104), bevel=0.028, segments=3, mat=m_iris, parent=pupil_piv, col=col)
        # Crisp glossy catchlights (rounded-square!)
        make_rbox(f'{p}glint1_{side}', (0.028, 0.014, 0.030), bevel=0.008, segments=2, loc=(-0.018, -0.011, 0.022), mat=m_glint, parent=pupil_piv, col=col)
        make_rbox(f'{p}glint2_{side}', (0.014, 0.014, 0.014), bevel=0.004, segments=2, loc=(0.018, -0.011, -0.020), mat=m_glint, parent=pupil_piv, col=col)

        # Star eyes overlay
        star = make_empty(f'{p}star_{side}', (0, -0.016, 0), parent=pupil_piv, col=col)
        make_rbox(f'{p}star_v_{side}', (0.020, 0.012, 0.076), bevel=0.004, mat=m_gold, parent=star, col=col)
        make_rbox(f'{p}star_h_{side}', (0.076, 0.012, 0.020), bevel=0.004, mat=m_gold, parent=star, col=col)

        # '> <' Pain / shock squeeze eyes (chunky beveled bars!)
        sq_arc = make_empty(f'{p}sq_arc_{side}', (sx * 0.128, face_y - 0.012, hz - 0.014), parent=head_sq, col=col)
        make_rbox(f'{p}sq_a1_{side}', (0.088, 0.024, 0.024), bevel=0.008, segments=2, loc=(0, 0, 0.018), rot=(0, -sx * 0.42, 0), mat=m_dark, parent=sq_arc, col=col)
        make_rbox(f'{p}sq_a2_{side}', (0.088, 0.024, 0.024), bevel=0.008, segments=2, loc=(0, 0, -0.018), rot=(0, sx * 0.42, 0), mat=m_dark, parent=sq_arc, col=col)

        # '^ ^' Happy laughing eyes (clean blocky-beveled chevron!)
        curved_arc = make_empty(f'{p}curved_arc_{side}', (sx * 0.128, face_y - 0.012, hz - 0.018), parent=head_sq, col=col)
        make_rbox(f'{p}cv_a1_{side}', (0.078, 0.024, 0.026), bevel=0.009, segments=2, loc=(-0.028, 0, 0.012), rot=(0, 0.48, 0), mat=m_dark, parent=curved_arc, col=col)
        make_rbox(f'{p}cv_a2_{side}', (0.078, 0.024, 0.026), bevel=0.009, segments=2, loc=(0.028, 0, 0.012), rot=(0, -0.48, 0), mat=m_dark, parent=curved_arc, col=col)

        face['eyes'][side] = {
            'grp': eye_grp, 'sclera': sclera, 'pupil': pupil_piv,
            'star': star, 'sq_arc': sq_arc, 'curved_arc': curved_arc,
        }
        # Crisp beveled rectangular eyebrows
        brow = make_rbox(f'{p}brow_{side}', (0.122, 0.028, 0.032), bevel=0.009, segments=2, loc=(sx * 0.128, face_y - 0.012, hz + 0.095), mat=m_hair, parent=head_sq, col=col)
        face['brows'][side] = brow
        # Soft rosy pill blush
        blush = make_rbox(f'{p}blush_{side}', (0.074, 0.012, 0.032), bevel=0.012, segments=2, loc=(sx * 0.192, face_y - 0.005, hz - 0.092), mat=m_blush, parent=head_sq, col=col)
        face['blush'][side] = blush

    # ===== 6 EXPRESSIVE 3D MOUTHS =====
    mz = hz - 0.142
    m_evil = make_empty(f'{p}m_evil_smirk', (0.018, face_y - 0.008, mz + 0.006), rot=(0, -0.16, 0), parent=head_sq, col=col)
    make_rbox(f'{p}m_ev_bg', (0.155, 0.022, 0.056), bevel=0.018, loc=(0, 0, 0), mat=m_dark, parent=m_evil, col=col)
    make_rbox(f'{p}m_ev_th', (0.134, 0.025, 0.034), bevel=0.010, loc=(0.004, -0.004, 0.004), mat=m_white, parent=m_evil, col=col)

    m_happy = make_empty(f'{p}m_happy', (0, face_y - 0.008, mz), parent=head_sq, col=col)
    make_rbox(f'{p}m_hap_c', (0.138, 0.026, 0.078), bevel=0.022, mat=m_mouth_in, parent=m_happy, col=col)
    make_rbox(f'{p}m_hap_t', (0.106, 0.020, 0.020), bevel=0.005, loc=(0, -0.006, 0.025), mat=m_white, parent=m_happy, col=col)
    make_rbox(f'{p}m_hap_tg', (0.072, 0.018, 0.028), bevel=0.010, loc=(0, -0.007, -0.020), mat=m_tongue, parent=m_happy, col=col)

    m_uhoh = make_empty(f'{p}m_uhoh', (0, face_y - 0.008, mz - 0.004), parent=head_sq, col=col)
    make_rbox(f'{p}m_uh_c', (0.068, 0.026, 0.078), bevel=0.020, mat=m_mouth_in, parent=m_uhoh, col=col)

    m_grit = make_empty(f'{p}m_grit', (0, face_y - 0.008, mz), parent=head_sq, col=col)
    make_rbox(f'{p}m_gr_bg', (0.155, 0.024, 0.058), bevel=0.014, mat=m_dark, parent=m_grit, col=col)
    make_rbox(f'{p}m_gr_th', (0.132, 0.026, 0.038), bevel=0.009, loc=(0, -0.004, 0), mat=m_white, parent=m_grit, col=col)

    m_scream = make_empty(f'{p}m_scream', (0, face_y - 0.008, mz - 0.016), parent=head_sq, col=col)
    make_rbox(f'{p}m_sc_cav', (0.188, 0.032, 0.142), bevel=0.034, mat=m_mouth_in, parent=m_scream, col=col)
    make_rbox(f'{p}m_sc_tup', (0.142, 0.026, 0.024), bevel=0.007, loc=(0, -0.007, 0.048), mat=m_white, parent=m_scream, col=col)
    make_rbox(f'{p}m_sc_tdn', (0.126, 0.024, 0.020), bevel=0.006, loc=(0, -0.007, -0.050), mat=m_white, parent=m_scream, col=col)
    make_rbox(f'{p}m_sc_tng', (0.095, 0.022, 0.046), bevel=0.014, loc=(0, -0.009, -0.022), mat=m_tongue, parent=m_scream, col=col)

    m_tri = make_empty(f'{p}m_giggle_tri', (0.0, face_y - 0.008, mz + 0.008), parent=head_sq, col=col)
    _make_tri_prism(f'{p}m_tri_rim', width=0.102, height=0.088, depth=0.022, bevel=0.008, loc=(0, 0.002, 0), mat=m_dark, parent=m_tri, col=col)
    _make_tri_prism(f'{p}m_tri_cav', width=0.080, height=0.068, depth=0.024, bevel=0.006, loc=(0, -0.003, 0.001), mat=m_mouth_in, parent=m_tri, col=col)
    make_rbox(f'{p}m_tri_tooth', (0.056, 0.018, 0.015), bevel=0.004, loc=(0, -0.010, 0.021), mat=m_white, parent=m_tri, col=col)

    face['mouths'] = {
        'evil_smirk': m_evil,
        'giggle_tri': m_tri,
        'happy_open': m_happy,
        'uhoh_o': m_uhoh,
        'grit_teeth': m_grit,
        'scream_huge': m_scream,
    }

    sw_L = make_cylinder(f'{p}sweat_L', 0.028, 0.004, 0.095, loc=(0.245, -0.215, hz + 0.075), rot=(0, -0.20, 0), mat=m_sweat, parent=head_sq, col=col)
    sw_R = make_cylinder(f'{p}sweat_R', 0.026, 0.004, 0.090, loc=(-0.248, -0.215, hz + 0.065), rot=(0, 0.22, 0), mat=m_sweat, parent=head_sq, col=col)
    face['fx'] = {
        'sweat_L': sw_L,
        'sweat_R': sw_R,
        'bandaid': bandaid,
        'swollen_hand_R': swollen_hand_R,
        'normal_hand_R_parts': normal_hand_R_parts,
        'suffocate_val': suff_val,
        'bruise_r_val': bruise_r_val,
    }

    rig = {
        'root': root, 'pelvis': pelvis, 'torso': torso, 'chest': chest,
        'neck': neck, 'head': head, 'head_squash': head_sq,
        'hair_grp': hair_grp, 'arms': arms, 'legs': legs, 'face': face,
    }
    set_face_v5(rig, 0, mouth='happy_open', sweat=0)
    return rig


def set_face_v5(
    rig,
    frame,
    mouth='happy_open',
    mouth_scale=(1.0, 1.0, 1.0),
    eye_scale=1.0,
    eye_squint_z=1.0,
    pupil_scale=1.0,
    gaze=(0.0, 0.0),
    star_eyes=False,
    squeeze_eyes=False,
    curved_eyes=False,
    brow_L=(0.0, 0.0),
    brow_R=(0.0, 0.0),
    show_brows=True,
    head_squash=(1.0, 1.0, 1.0),
    sweat=0,
    blush_scale=1.0,
    suffocate=0.0,
    bandaid=False,
    swollen_R=False,
    bruise_R=0.0,
):
    hz = 0.275
    face_y = -0.268
    face = rig['face']
    key_transform(rig['head_squash'], frame, scale=head_squash)

    show_open = (not squeeze_eyes) and (not curved_eyes)
    for side, sx in (('L', 1), ('R', -1)):
        e = face['eyes'][side]
        _vis_rec(e['grp'], show_open, frame)
        _vis_rec(e['sq_arc'], squeeze_eyes, frame)
        _vis_rec(e['curved_arc'], curved_eyes, frame)
        _vis_rec(e['star'], show_open and star_eyes, frame)
        key_transform(e['grp'], frame, scale=(eye_scale, 1.0, eye_scale * eye_squint_z))
        key_transform(e['curved_arc'], frame, scale=(eye_scale, 1.0, eye_scale * eye_squint_z))
        key_transform(e['pupil'], frame, loc=(gaze[0], -0.015, -0.004 + gaze[1]), scale=(pupil_scale, 1.0, pupil_scale))

        bdz, btilt = brow_L if side == 'L' else brow_R
        _vis_rec(face['brows'][side], show_brows, frame)
        key_transform(face['brows'][side], frame, loc=(sx * 0.128, face_y - 0.012, hz + 0.095 + bdz), rot=(0, btilt, 0))
        key_transform(face['blush'][side], frame, scale=(blush_scale, 1.0, blush_scale))

    for mname, mobj in face['mouths'].items():
        _vis_rec(mobj, mname == mouth, frame)
        if mname == mouth:
            key_transform(mobj, frame, scale=mouth_scale)

    _vis_rec(face['fx']['sweat_R'], sweat >= 1, frame)
    _vis_rec(face['fx']['sweat_L'], sweat >= 2, frame)
    _vis_rec(face['fx']['bandaid'], bandaid, frame)
    _vis_rec(face['fx']['swollen_hand_R'], swollen_R, frame)
    for part in face['fx']['normal_hand_R_parts']:
        _vis_rec(part, not swollen_R, frame)

    sv = face['fx']['suffocate_val']
    sv.outputs[0].default_value = suffocate
    sv.outputs[0].keyframe_insert('default_value', frame=frame)

    bv = face['fx']['bruise_r_val']
    bv.outputs[0].default_value = bruise_R
    bv.outputs[0].keyframe_insert('default_value', frame=frame)


def apply_body_pose_v5(rig, pose_dict, frame):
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
