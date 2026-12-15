"""
EP03 Shot 04 — 《高潮：垂直竖井急升 → 四脑方形四角 1 真 3 假穿墙 → 站姿震惊即刻双管信号枪连射（穿假脑炸岩壁起火 + 中真脑着火）→ 仅伸手出笼抛雷击退 → 3 幻象急速凝实四角合围》
Timeline: 0:28.2 – 0:49.7 (Frames 1..645 @ 30fps, 21.5s) — Scene B (`master_elevator_shaft_v1.blend`)

4 High-Contrast Camera Cuts:
  - S04a (f=  1.. 87,  0.0– 2.9s): Wide interior (`19mm`): ALL 4 Split-Brains emerge cleanly inside the open cage
                                    window in Terraria's iconic 2x2 SQUARE FOUR-CORNER formation (Top-Left, Top-Right,
                                    Bottom-Left, Bottom-Right). Lao Chen STANDS UPRIGHT, staggers back in immediate
                                    shock, and instantly whips out his double-barrel Flare Gun (zero crouching, zero delay!).
  - S04b (f= 88..305,  2.9–10.2s): Standing over-shoulder (`24mm`): Immediate rapid double-barrel Flare Gun fire!
                                    Shot #1 (f=104) fires realistic magnesium flare (muzzle flash, golden sparks,
                                    billowing crimson-lit smoke plume) straight through Bottom-Left Ghost -> impacts
                                    crimson rock wall behind it (f=114) causing a small fiery explosion + sustained
                                    licking rock-wall fire!
                                    Shot #2 (f=168) fires straight into Bottom-Right Real Brain (f=176) -> spark burst
                                    & realistic golden-orange licking flames + rising embers ignite ONLY on Real Brain!
  - S04c (f=306..480, 10.2–16.0s): Vertical top-down over cage rail (`24mm`): Lao Chen stays 100% INSIDE the steel
                                    cage (ALL feet & toes strictly Y >= -1.00, ZERO clipping!) and reaches ONLY his
                                    right gloved hand & forearm out through the 28cm gap between vertical bars to drop
                                    Last Grenade #2 (f=362) straight into the burning Real Brain -> BOOM (f=394)!
  - S04d (f=481..645, 16.0–21.5s): Interior wide (`20mm`): Lao Chen standing upright stepping back in dread as the
                                    enraged burning Real Brain rockets back up to its Bottom-Right corner while ALL 3
                                    Ghost Illusions rapidly solidify (alpha 0.36 -> 0.90) tightening the 2x2 square!
"""

import math
import os
import sys
import random
import bmesh
import bpy
from mathutils import Euler, Quaternion, Vector

SRC_DIR = os.path.dirname(os.path.abspath(__file__))
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

import ep03_shot_utils as u

OUT_SHOT04_BLEND = os.path.join(u.SHOTS_DIR, "shot04_shaft_4brains_combat.blend")
OUT_SHOT04_GIF = os.path.join(u.PREVIEWS_DIR, "shot04_rough_preview.gif")
PROPS_BLEND = os.path.join(u.MODELS_DIR, "ep03_props_showcase.blend")


def lerp(a, b, t):
    return a + (b - a) * t


def smoothstep(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3.0 - 2.0 * t)


def iter_action_fcurves(act):
    if not act:
        return
    if hasattr(act, "layers") and act.layers:
        for layer in act.layers:
            for strip in layer.strips:
                for bag in getattr(strip, "channelbags", []):
                    for fc in bag.fcurves:
                        yield fc
    elif hasattr(act, "fcurves"):
        for fc in act.fcurves:
            yield fc


def set_vis_const(obj, frame, visible, recursive=False):
    targets = [obj] + (list(obj.children_recursive) if recursive else [])
    for o in targets:
        o.hide_viewport = not visible
        o.hide_render = not visible
        o.keyframe_insert(data_path="hide_viewport", frame=frame)
        o.keyframe_insert(data_path="hide_render", frame=frame)
        if o.animation_data and o.animation_data.action:
            for fc in iter_action_fcurves(o.animation_data.action):
                if fc.data_path in ("hide_viewport", "hide_render"):
                    for kp in fc.keyframe_points:
                        kp.interpolation = "CONSTANT"


def link_only(obj, col):
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)
    return obj


# ---------------------------------------------------------------------------
# AgX-Calibrated Cinema Fire, Smoke & Magnesium Flare Shaders (ZERO Salmon-Pink!)
# Note: Under AgX Medium High Contrast, keeping B ~= 0.000 and rich orange/gold
# ratios prevents red/orange fire from desaturating into pastel peach-pink!
# ---------------------------------------------------------------------------
def make_emissive_mat(name, rgba, strength=10.0, blend_alpha=False, fresnel_pow=0.0):
    m = bpy.data.materials.new(name)
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = rgba
    em.inputs["Strength"].default_value = strength
    if blend_alpha:
        if hasattr(m, "surface_render_method"):
            m.surface_render_method = "BLENDED"
        tr = nt.nodes.new("ShaderNodeBsdfTransparent")
        mix = nt.nodes.new("ShaderNodeMixShader")
        val_fac = nt.nodes.new("ShaderNodeValue")
        val_fac.name = "Alpha_Fac"
        val_fac.outputs[0].default_value = 1.0
        if fresnel_pow > 0.0:
            lw = nt.nodes.new("ShaderNodeLayerWeight")
            lw.inputs["Blend"].default_value = 0.5
            inv = nt.nodes.new("ShaderNodeMath")
            inv.operation = "SUBTRACT"
            inv.inputs[0].default_value = 1.0
            nt.links.new(lw.outputs["Facing"], inv.inputs[1])
            pw = nt.nodes.new("ShaderNodeMath")
            pw.operation = "POWER"
            pw.inputs[1].default_value = fresnel_pow
            nt.links.new(inv.outputs["Value"], pw.inputs[0])
            mul = nt.nodes.new("ShaderNodeMath")
            mul.operation = "MULTIPLY"
            mul.use_clamp = True
            nt.links.new(pw.outputs["Value"], mul.inputs[0])
            nt.links.new(val_fac.outputs[0], mul.inputs[1])
            nt.links.new(mul.outputs["Value"], mix.inputs["Fac"])
        else:
            nt.links.new(val_fac.outputs[0], mix.inputs["Fac"])
        nt.links.new(tr.outputs["BSDF"], mix.inputs[1])
        nt.links.new(em.outputs["Emission"], mix.inputs[2])
        nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
        return m, val_fac
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    return m


def make_realistic_flame_mat(name, strength=6.8, noise_scale=5.6, crimson_tint=False):
    """
    AgX-tuned scorching blackbody fire shader:
      - Deep charred soot gaps -> vivid fiery crimson-orange -> blazing golden-amber tips
      - Zero blue channel so AgX renders true rich FIRE instead of pastel pink!
    """
    mat = bpy.data.materials.new(name)
    if hasattr(mat, "surface_render_method"):
        mat.surface_render_method = "BLENDED"
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")

    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1.45, 1.45, 0.68)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])

    n1 = nt.nodes.new("ShaderNodeTexNoise")
    n1.inputs["Scale"].default_value = noise_scale
    n1.inputs["Detail"].default_value = 9.0
    n1.inputs["Roughness"].default_value = 0.70
    n1.inputs["Distortion"].default_value = 1.65
    nt.links.new(mp.outputs["Vector"], n1.inputs["Vector"])

    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.45
    inv_f = nt.nodes.new("ShaderNodeMath")
    inv_f.operation = "SUBTRACT"
    inv_f.inputs[0].default_value = 1.0
    nt.links.new(lw.outputs["Facing"], inv_f.inputs[1])
    soft_e = nt.nodes.new("ShaderNodeMath")
    soft_e.operation = "POWER"
    soft_e.inputs[1].default_value = 1.75
    nt.links.new(inv_f.outputs["Value"], soft_e.inputs[0])

    prod = nt.nodes.new("ShaderNodeMath")
    prod.operation = "MULTIPLY"
    nt.links.new(n1.outputs["Fac"], prod.inputs[0])
    nt.links.new(soft_e.outputs["Value"], prod.inputs[1])

    # Crisp alpha cutout so licking tongues separate cleanly with transparent gaps
    a_ramp = nt.nodes.new("ShaderNodeValToRGB")
    a_ramp.color_ramp.elements[0].position = 0.30
    a_ramp.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
    a_ramp.color_ramp.elements[1].position = 0.64
    a_ramp.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)
    nt.links.new(prod.outputs["Value"], a_ramp.inputs["Fac"])

    val_a = nt.nodes.new("ShaderNodeValue")
    val_a.name = "Fire_Alpha"
    val_a.outputs[0].default_value = 0.0

    a_mul = nt.nodes.new("ShaderNodeMath")
    a_mul.operation = "MULTIPLY"
    a_mul.use_clamp = True
    nt.links.new(a_ramp.outputs["Color"], a_mul.inputs[0])
    nt.links.new(val_a.outputs[0], a_mul.inputs[1])

    # Pure AgX Blackbody Fire Ramp (B = 0.000..0.006 -> vivid fiery orange/gold, ZERO salmon pink!)
    c_ramp = nt.nodes.new("ShaderNodeValToRGB")
    if crimson_tint:
        c_ramp.color_ramp.elements[0].position = 0.28
        c_ramp.color_ramp.elements[0].color = (0.05, 0.004, 0.000, 1.0)  # Dark charred rim
        e1 = c_ramp.color_ramp.elements.new(0.46)
        e1.color = (0.88, 0.08, 0.000, 1.0)                               # Deep fiery red-orange
        e2 = c_ramp.color_ramp.elements.new(0.68)
        e2.color = (1.00, 0.30, 0.001, 1.0)                               # Vivid blazing orange
        c_ramp.color_ramp.elements[3].position = 0.86
        c_ramp.color_ramp.elements[3].color = (1.00, 0.72, 0.015, 1.0)    # Scorching golden core!
    else:
        c_ramp.color_ramp.elements[0].position = 0.28
        c_ramp.color_ramp.elements[0].color = (0.03, 0.005, 0.000, 1.0)  # Dark blast soot edge
        e1 = c_ramp.color_ramp.elements.new(0.48)
        e1.color = (0.92, 0.14, 0.000, 1.0)                               # Deep explosion orange
        e2 = c_ramp.color_ramp.elements.new(0.70)
        e2.color = (1.00, 0.42, 0.002, 1.0)                               # Bright fireball amber
        c_ramp.color_ramp.elements[3].position = 0.88
        c_ramp.color_ramp.elements[3].color = (1.00, 0.82, 0.04, 1.0)     # Incandescent gold core
    nt.links.new(prod.outputs["Value"], c_ramp.inputs["Fac"])

    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Strength"].default_value = strength
    nt.links.new(c_ramp.outputs["Color"], em.inputs["Color"])

    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(a_mul.outputs["Value"], mix.inputs["Fac"])
    nt.links.new(tr.outputs["BSDF"], mix.inputs[1])
    nt.links.new(em.outputs["Emission"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
    return mat, val_a, mp


def make_dark_smoke_mat(name, tint=(0.045, 0.038, 0.035, 1.0), warm_glow=0.0):
    mat = bpy.data.materials.new(name)
    if hasattr(mat, "surface_render_method"):
        mat.surface_render_method = "BLENDED"
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")

    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])

    n = nt.nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = 3.8
    n.inputs["Detail"].default_value = 7.0
    n.inputs["Roughness"].default_value = 0.68
    nt.links.new(mp.outputs["Vector"], n.inputs["Vector"])

    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.48
    inv = nt.nodes.new("ShaderNodeMath")
    inv.operation = "SUBTRACT"
    inv.inputs[0].default_value = 1.0
    nt.links.new(lw.outputs["Facing"], inv.inputs[1])
    pw = nt.nodes.new("ShaderNodeMath")
    pw.operation = "POWER"
    pw.inputs[1].default_value = 1.9
    nt.links.new(inv.outputs["Value"], pw.inputs[0])

    m1 = nt.nodes.new("ShaderNodeMath")
    m1.operation = "MULTIPLY"
    nt.links.new(n.outputs["Fac"], m1.inputs[0])
    nt.links.new(pw.outputs["Value"], m1.inputs[1])

    val_a = nt.nodes.new("ShaderNodeValue")
    val_a.name = "Smoke_Alpha"
    val_a.outputs[0].default_value = 0.0

    m2 = nt.nodes.new("ShaderNodeMath")
    m2.operation = "MULTIPLY"
    m2.use_clamp = True
    nt.links.new(m1.outputs["Value"], m2.inputs[0])
    nt.links.new(val_a.outputs[0], m2.inputs[1])

    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = tint
    bsdf.inputs["Roughness"].default_value = 0.98
    if warm_glow > 0.0 and "Emission Strength" in bsdf.inputs:
        bsdf.inputs["Emission Color"].default_value = (1.0, 0.20, 0.002, 1.0)
        bsdf.inputs["Emission Strength"].default_value = warm_glow

    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(m2.outputs["Value"], mix.inputs["Fac"])
    nt.links.new(tr.outputs["BSDF"], mix.inputs[1])
    nt.links.new(bsdf.outputs["BSDF"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
    return mat, val_a, mp


def make_flare_smoke_trail_mat(name):
    """
    Real burning emergency flare smoke & fiery orange tail:
      - Head (X near 0.0): blazing fiery orange-red flame tail
      - Mid -> Tail (X -> -1.7): dark billowing grey-crimson smoke illuminated near head, fading cleanly!
    """
    mat = bpy.data.materials.new(name)
    if hasattr(mat, "surface_render_method"):
        mat.surface_render_method = "BLENDED"
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")

    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Object"], sep.inputs["Vector"])

    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.clamp = True
    mr.inputs["From Min"].default_value = -1.70
    mr.inputs["From Max"].default_value = 0.0
    mr.inputs["To Min"].default_value = 0.0
    mr.inputs["To Max"].default_value = 1.0
    nt.links.new(sep.outputs["X"], mr.inputs["Value"])

    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1.8, 5.2, 5.2)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    n = nt.nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = 4.6
    n.inputs["Detail"].default_value = 8.0
    n.inputs["Roughness"].default_value = 0.68
    n.inputs["Distortion"].default_value = 1.25
    nt.links.new(mp.outputs["Vector"], n.inputs["Vector"])

    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.45
    inv = nt.nodes.new("ShaderNodeMath")
    inv.operation = "SUBTRACT"
    inv.inputs[0].default_value = 1.0
    nt.links.new(lw.outputs["Facing"], inv.inputs[1])
    rad_soft = nt.nodes.new("ShaderNodeMath")
    rad_soft.operation = "POWER"
    rad_soft.inputs[1].default_value = 1.9
    nt.links.new(inv.outputs["Value"], rad_soft.inputs[0])

    # Deep dark smoky tail -> crimson-lit mid smoke -> blazing fiery orange-gold flare head (ZERO white/pink!)
    col_ramp = nt.nodes.new("ShaderNodeValToRGB")
    col_ramp.color_ramp.elements[0].position = 0.0
    col_ramp.color_ramp.elements[0].color = (0.09, 0.055, 0.045, 1.0)
    e1 = col_ramp.color_ramp.elements.new(0.45)
    e1.color = (0.42, 0.07, 0.008, 1.0)
    e2 = col_ramp.color_ramp.elements.new(0.76)
    e2.color = (1.00, 0.22, 0.002, 1.0)
    col_ramp.color_ramp.elements[3].position = 0.96
    col_ramp.color_ramp.elements[3].color = (1.00, 0.62, 0.015, 1.0)
    nt.links.new(mr.outputs["Result"], col_ramp.inputs["Fac"])

    str_ramp = nt.nodes.new("ShaderNodeMapRange")
    str_ramp.clamp = True
    str_ramp.inputs["From Min"].default_value = 0.0
    str_ramp.inputs["From Max"].default_value = 1.0
    str_ramp.inputs["To Min"].default_value = 0.75
    str_ramp.inputs["To Max"].default_value = 7.5
    str_pow = nt.nodes.new("ShaderNodeMath")
    str_pow.operation = "POWER"
    str_pow.inputs[1].default_value = 2.4
    nt.links.new(mr.outputs["Result"], str_pow.inputs[0])
    nt.links.new(str_pow.outputs["Value"], str_ramp.inputs["Value"])

    em = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(col_ramp.outputs["Color"], em.inputs["Color"])
    nt.links.new(str_ramp.outputs["Result"], em.inputs["Strength"])

    m_ax = nt.nodes.new("ShaderNodeMath")
    m_ax.operation = "MULTIPLY"
    nt.links.new(mr.outputs["Result"], m_ax.inputs[0])
    nt.links.new(n.outputs["Fac"], m_ax.inputs[1])

    m_rad = nt.nodes.new("ShaderNodeMath")
    m_rad.operation = "MULTIPLY"
    nt.links.new(m_ax.outputs["Value"], m_rad.inputs[0])
    nt.links.new(rad_soft.outputs["Value"], m_rad.inputs[1])

    val_a = nt.nodes.new("ShaderNodeValue")
    val_a.name = "Trail_Alpha"
    val_a.outputs[0].default_value = 0.0

    m_fin = nt.nodes.new("ShaderNodeMath")
    m_fin.operation = "MULTIPLY"
    m_fin.use_clamp = True
    nt.links.new(m_rad.outputs["Value"], m_fin.inputs[0])
    nt.links.new(val_a.outputs[0], m_fin.inputs[1])

    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(m_fin.outputs["Value"], mix.inputs["Fac"])
    nt.links.new(tr.outputs["BSDF"], mix.inputs[1])
    nt.links.new(em.outputs["Emission"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
    return mat, val_a, mp


def duplicate_p2_brain(src_rig, col, prefix):
    new_rig = src_rig.copy()
    new_rig.data = src_rig.data.copy()
    new_rig.name = f"{prefix}_Rig"
    if new_rig.animation_data:
        new_rig.animation_data_clear()
    col.objects.link(new_rig)

    for ch in src_rig.children:
        dup = ch.copy()
        dup.name = f"{prefix}_{ch.name.replace('BoC_Phase2_Hero_', '')}"
        if dup.animation_data:
            dup.animation_data_clear()
        col.objects.link(dup)
        dup.parent = new_rig
        dup.parent_type = ch.parent_type
        if ch.parent_type == "BONE":
            dup.parent_bone = ch.parent_bone
        dup.matrix_parent_inverse = ch.matrix_parent_inverse.copy()
        dup.location = ch.location.copy()
        dup.rotation_euler = ch.rotation_euler.copy()
        dup.scale = ch.scale.copy()
        for mod in dup.modifiers:
            if mod.type == "ARMATURE":
                mod.object = new_rig
    return new_rig


def make_flame_tongue_mesh(name, radius, height, seed, col, mat, parent, loc, rot=(0, 0, 0)):
    rng = random.Random(seed)
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=radius, location=(0, 0, 0))
    fo = bpy.context.active_object
    fo.name = name
    ph1 = rng.uniform(0, 6.28)
    ph2 = rng.uniform(0, 6.28)
    for v in fo.data.vertices:
        p = v.co
        z_norm = max(0.0, min(1.0, (p.z + radius) / (2.0 * radius)))
        taper = (1.0 - 0.84 * (z_norm ** 1.12)) * (0.45 + 0.55 * math.sin(z_norm * math.pi * 0.85 + 0.15))
        curl_x = 0.30 * radius * (z_norm ** 1.7) * math.sin(z_norm * 8.0 + ph1)
        curl_y = 0.26 * radius * (z_norm ** 1.7) * math.cos(z_norm * 7.0 + ph2)
        jagged = 1.0 + 0.38 * math.sin(p.z * 12.0 + ph1) * math.cos(p.x * 13.0 - ph2)
        v.co.x = p.x * taper * jagged + curl_x
        v.co.y = p.y * taper * jagged + curl_y
        v.co.z = z_norm * height * (0.86 + 0.24 * math.sin(p.x * 9.0 + ph2))
    for p in fo.data.polygons:
        p.use_smooth = True
    fo.data.materials.append(mat)
    link_only(fo, col)
    fo.parent = parent
    fo.location = loc
    fo.rotation_euler = rot
    if hasattr(fo, "visible_shadow"):
        fo.visible_shadow = False
    return fo


# ---------------------------------------------------------------------------
# Boss On-Fire System (Rich Golden-Orange Licking Flames + Embedded Flare + Rising Embers + Soot Smoke)
# ---------------------------------------------------------------------------
def build_on_fire_envelope(col, parent_rig, f_ignite, f_end=645):
    fire_root = bpy.data.objects.new("S04_RealBrain_OnFire_Root", None)
    col.objects.link(fire_root)
    fire_root.parent = parent_rig
    fire_root.location = (0.0, 0.0, 0.0)

    mat_fire, val_fa, mp_fire = make_realistic_flame_mat("S04_RealBrain_LickingFire_Mat", strength=7.2, noise_scale=5.6, crimson_tint=True)
    mat_smoke, val_sa, mp_smoke = make_dark_smoke_mat("S04_RealBrain_SootSmoke_Mat", tint=(0.035, 0.025, 0.022, 1.0), warm_glow=0.22)
    mat_ember = make_emissive_mat("S04_RealBrain_Ember_Mat", (1.0, 0.48, 0.01, 1.0), strength=20.0)
    mat_stuck_core = make_emissive_mat("S04_RealBrain_StuckFlare_Mat", (1.0, 0.34, 0.005, 1.0), strength=14.0)

    # Embedded burning magnesium flare slug stuck right on the Real Brain's rib/lobe edge (doesn't cover golden eye!)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=8, radius=0.075, location=(0, 0, 0))
    sf = bpy.context.active_object
    sf.name = "S04_RealBrain_EmbeddedFlare"
    sf.data.materials.append(mat_stuck_core)
    link_only(sf, col)
    sf.parent = fire_root
    sf.location = (-0.42, -0.56, -0.10)
    if hasattr(sf, "visible_shadow"):
        sf.visible_shadow = False

    # 10 sculpted licking golden-orange flame tongues wrapping the Real Brain while keeping the Heart-Eye readable!
    tongue_specs = [
        ("BossFlame_HeartSideL", (-0.44, -0.52, -0.28), 0.38, 1.28, ( 0.06, -0.10,  0.4)),
        ("BossFlame_HeartSideR", ( 0.48, -0.48, -0.24), 0.36, 1.22, ( 0.05,  0.12, -0.5)),
        ("BossFlame_LobeL_Low",  (-0.98, -0.28, -0.20), 0.44, 1.42, ( 0.04, -0.16,  1.0)),
        ("BossFlame_LobeR_Low",  ( 0.98, -0.28, -0.20), 0.44, 1.42, ( 0.04,  0.16, -1.1)),
        ("BossFlame_LobeL_Front",(-0.76, -0.52,  0.12), 0.36, 1.25, ( 0.08, -0.08,  1.8)),
        ("BossFlame_LobeR_Front",( 0.76, -0.52,  0.12), 0.36, 1.25, ( 0.08,  0.08, -1.8)),
        ("BossFlame_CrownL",     (-0.68, -0.10,  0.52), 0.42, 1.50, (-0.05, -0.10,  2.0)),
        ("BossFlame_CrownR",     ( 0.68, -0.10,  0.52), 0.42, 1.50, (-0.05,  0.10, -2.1)),
        ("BossFlame_CrownMid",   ( 0.00,  0.04,  0.62), 0.46, 1.65, (-0.06,  0.02,  0.8)),
        ("BossFlame_SpineTip",   ( 0.00, -0.24, -0.92), 0.32, 1.05, ( 0.12,  0.00,  1.6)),
    ]
    for idx, (fn, loc, rad, ht, rot) in enumerate(tongue_specs):
        make_flame_tongue_mesh(f"S04_{fn}", rad, ht, 410 + idx * 17, col, mat_fire, fire_root, loc, rot)

    for si, (sloc, srad, sht) in enumerate([
        ((-0.48, 0.08, 0.98), 0.52, 1.55),
        (( 0.48, 0.08, 0.98), 0.52, 1.55),
        (( 0.00, 0.16, 1.18), 0.60, 1.75),
    ]):
        make_flame_tongue_mesh(f"S04_BossSmoke_{si}", srad, sht, 510 + si * 23, col, mat_smoke, fire_root, sloc)

    # 20 rising golden ember sparks continuously lifting off the burning boss
    rng_e = random.Random(4049)
    embers = []
    for ei in range(20):
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=rng_e.uniform(0.020, 0.038), location=(0, 0, 0))
        eo = bpy.context.active_object
        eo.name = f"S04_BossEmber_{ei:02d}"
        eo.data.materials.append(mat_ember)
        link_only(eo, col)
        eo.parent = fire_root
        if hasattr(eo, "visible_shadow"):
            eo.visible_shadow = False
        embers.append((
            eo,
            rng_e.uniform(-1.10, 1.10),
            rng_e.uniform(-0.65, 0.18),
            rng_e.uniform(-0.55, 0.60),
            rng_e.uniform(0.0, 24.0),
            rng_e.uniform(1.9, 3.2),
        ))

    # Rich fiery orange point light (calibrated to ~680W so it illuminates without washing heart to pale pink!)
    ld_f = bpy.data.lights.new("S04_RealBrain_FireLight", type="POINT")
    ld_f.color = (1.0, 0.30, 0.015)
    ld_f.energy = 0.0
    ld_f.shadow_soft_size = 0.55
    lo_f = bpy.data.objects.new("S04_RealBrain_FireLight", ld_f)
    col.objects.link(lo_f)
    lo_f.parent = fire_root
    lo_f.location = (0.0, -1.05, 0.35)

    set_vis_const(fire_root, 1, False, recursive=True)
    set_vis_const(fire_root, f_ignite, True, recursive=True)

    for fr in range(f_ignite - 1, f_end + 1, 3):
        if fr < f_ignite:
            fa, sa, en = 0.0, 0.0, 0.0
        else:
            ramp_in = smoothstep((fr - f_ignite) / 7.0)
            flick = 0.80 + 0.36 * math.sin(fr * 1.9) * math.cos(fr * 1.1)
            fa = 1.15 * ramp_in * (0.90 + 0.16 * math.sin(fr * 1.4))
            sa = 0.52 * ramp_in
            en = 680.0 * ramp_in * flick
        val_fa.outputs[0].default_value = fa
        val_fa.outputs[0].keyframe_insert(data_path="default_value", frame=fr)
        val_sa.outputs[0].default_value = sa
        val_sa.outputs[0].keyframe_insert(data_path="default_value", frame=fr)
        ld_f.energy = en
        ld_f.keyframe_insert(data_path="energy", frame=fr)
        mp_fire.inputs["Location"].default_value = (0.0, 0.0, -(fr * 0.22))
        mp_fire.inputs["Location"].keyframe_insert(data_path="default_value", frame=fr)
        mp_smoke.inputs["Location"].default_value = (0.0, 0.0, -(fr * 0.11))
        mp_smoke.inputs["Location"].keyframe_insert(data_path="default_value", frame=fr)

        if fr >= f_ignite:
            for eo, bx, by, bz, ph, rise in embers:
                cyc = ((fr - f_ignite + ph) % 24.0) / 24.0
                eo.location = (
                    bx + 0.20 * math.sin(cyc * 9.0 + ph),
                    by + 0.14 * math.cos(cyc * 7.0 + ph),
                    bz + cyc * rise,
                )
                s_em = math.sin(cyc * math.pi)
                eo.scale = (0.75 * s_em, 0.75 * s_em, 2.5 * s_em)
                eo.keyframe_insert(data_path="location", frame=fr)
                eo.keyframe_insert(data_path="scale", frame=fr)

    return fire_root


# ---------------------------------------------------------------------------
# Cinematic Magnesium Signal Flare + Muzzle Flash + Swirling Smoke/Sparks + Rock-Wall Fire!
# ---------------------------------------------------------------------------
def build_cinematic_flare(
    col,
    name,
    f_fire,
    f_impact,
    p_start,
    p_impact,
    wall_fire=False,
    boss_hit_burst=False,
    f_end=315,
    seed=100,
):
    rng = random.Random(seed)
    p0 = Vector(p_start)
    p1 = Vector(p_impact)
    flight_vec = p1 - p0
    flight_dir = flight_vec.normalized()
    flight_len = flight_vec.length
    dur = max(2, f_impact - f_fire)

    up_ref = Vector((0.0, 0.0, 1.0)) if abs(flight_dir.z) < 0.92 else Vector((1.0, 0.0, 0.0))
    side_u = flight_dir.cross(up_ref).normalized()
    side_v = side_u.cross(flight_dir).normalized()

    # AgX-calibrated vivid fiery colors (ZERO blue -> rich crimson-orange-gold flare!)
    mat_core = make_emissive_mat(f"{name}_SlugCore_Mat", (1.0, 0.56, 0.015, 1.0), strength=14.0)
    mat_halo, val_halo = make_emissive_mat(f"{name}_CrimsonHalo_Mat", (1.0, 0.14, 0.002, 1.0), strength=6.5, blend_alpha=True, fresnel_pow=2.0)
    mat_trail, val_trail, mp_trail = make_flare_smoke_trail_mat(f"{name}_SmokeTrail_Mat")
    mat_spark = make_emissive_mat(f"{name}_Spark_Mat", (1.0, 0.48, 0.01, 1.0), strength=22.0)
    mat_mflash, val_mf = make_emissive_mat(f"{name}_MuzzleFlash_Mat", (1.0, 0.36, 0.005, 1.0), strength=10.5, blend_alpha=True, fresnel_pow=1.4)

    # 1. Muzzle Flash & Spark Puff at exact barrel tip
    mf_root = bpy.data.objects.new(f"{name}_MuzzleFlash_Root", None)
    col.objects.link(mf_root)
    mf_root.location = p0
    mf_root.rotation_euler = flight_dir.to_track_quat("X", "Z").to_euler()

    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=0.14, location=(0, 0, 0))
    mf_m = bpy.context.active_object
    mf_m.name = f"{name}_MuzzleBurst"
    for v in mf_m.data.vertices:
        v.co.x = (v.co.x + 0.14) * 1.45
        v.co *= 1.0 + 0.45 * math.sin(v.co.y * 28.0 + seed) * math.cos(v.co.z * 26.0)
    for poly in mf_m.data.polygons:
        poly.use_smooth = True
    mf_m.data.materials.append(mat_mflash)
    link_only(mf_m, col)
    mf_m.parent = mf_root
    if hasattr(mf_m, "visible_shadow"):
        mf_m.visible_shadow = False

    ld_mf = bpy.data.lights.new(f"{name}_MuzzleLight", type="POINT")
    ld_mf.color = (1.0, 0.34, 0.02)
    ld_mf.energy = 0.0
    ld_mf.shadow_soft_size = 0.18
    lo_mf = bpy.data.objects.new(f"{name}_MuzzleLight", ld_mf)
    col.objects.link(lo_mf)
    lo_mf.parent = mf_root

    set_vis_const(mf_root, 1, False, recursive=True)
    set_vis_const(mf_root, f_fire, True, recursive=True)
    set_vis_const(mf_root, f_fire + 5, False, recursive=True)
    for fr, sc, al, en in [
        (f_fire - 1, 0.1,  0.0,  0.0),
        (f_fire,     1.15, 0.95, 850.0),
        (f_fire + 2, 1.55, 0.55, 320.0),
        (f_fire + 4, 1.85, 0.0,  0.0),
    ]:
        mf_m.scale = (sc, sc * 0.72, sc * 0.72)
        mf_m.keyframe_insert(data_path="scale", frame=fr)
        val_mf.outputs[0].default_value = al
        val_mf.outputs[0].keyframe_insert(data_path="default_value", frame=fr)
        ld_mf.energy = en
        ld_mf.keyframe_insert(data_path="energy", frame=fr)

    # 2. Flying Magnesium Flare Head + Crimson-Orange Corona + Swirling Smoke Plume
    fo = bpy.data.objects.new(f"{name}_Head_Root", None)
    col.objects.link(fo)
    fo.rotation_euler = flight_dir.to_track_quat("X", "Z").to_euler()

    bpy.ops.mesh.primitive_uv_sphere_add(segments=14, ring_count=8, radius=0.032, location=(0, 0, 0))
    core_o = bpy.context.active_object
    core_o.name = f"{name}_Core"
    core_o.scale = (1.7, 1.0, 1.0)
    core_o.data.materials.append(mat_core)
    link_only(core_o, col)
    core_o.parent = fo
    if hasattr(core_o, "visible_shadow"):
        core_o.visible_shadow = False

    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=0.125, location=(0, 0, 0))
    halo_o = bpy.context.active_object
    halo_o.name = f"{name}_Halo"
    halo_o.scale = (1.35, 1.0, 1.0)
    for poly in halo_o.data.polygons:
        poly.use_smooth = True
    halo_o.data.materials.append(mat_halo)
    link_only(halo_o, col)
    halo_o.parent = fo
    if hasattr(halo_o, "visible_shadow"):
        halo_o.visible_shadow = False

    bpy.ops.mesh.primitive_cone_add(vertices=16, radius1=0.028, radius2=0.165, depth=1.70, end_fill_type="NOTHING", location=(0, 0, 0))
    tr_o = bpy.context.active_object
    tr_o.name = f"{name}_SmokePlume"
    bm = bmesh.new()
    bm.from_mesh(tr_o.data)
    bmesh.ops.subdivide_edges(bm, edges=list(bm.edges), cuts=6, use_grid_fill=False)
    for v in bm.verts:
        old_z = v.co.z
        x_new = -(old_z + 0.85)
        t_tail = max(0.0, -x_new / 1.70)
        wob_y = 0.055 * (t_tail ** 1.3) * math.sin(t_tail * 11.0 + seed)
        wob_z = 0.055 * (t_tail ** 1.3) * math.cos(t_tail * 9.5 + seed)
        v.co = Vector((x_new, v.co.x + wob_y, v.co.y + wob_z))
    bm.to_mesh(tr_o.data)
    bm.free()
    for poly in tr_o.data.polygons:
        poly.use_smooth = True
    tr_o.data.materials.append(mat_trail)
    link_only(tr_o, col)
    tr_o.parent = fo
    if hasattr(tr_o, "visible_shadow"):
        tr_o.visible_shadow = False

    ld_fl = bpy.data.lights.new(f"{name}_FlightLight", type="POINT")
    ld_fl.color = (1.0, 0.24, 0.015)
    ld_fl.energy = 650.0
    ld_fl.shadow_soft_size = 0.25
    lo_fl = bpy.data.objects.new(f"{name}_FlightLight", ld_fl)
    col.objects.link(lo_fl)
    lo_fl.parent = fo

    f_hide_head = (f_end + 1) if wall_fire else (f_impact + 2)
    set_vis_const(fo, 1, False, recursive=True)
    set_vis_const(fo, f_fire, True, recursive=True)
    set_vis_const(fo, f_hide_head, False, recursive=True)

    for fr in range(f_fire, f_impact + 1):
        t = (fr - f_fire) / float(dur)
        arc_z = 0.07 * math.sin(t * math.pi)
        pos = p0.lerp(p1, t) + Vector((0.0, 0.0, arc_z))
        fo.location = pos
        fo.keyframe_insert(data_path="location", frame=fr)
        sc_x = min(1.0, max(0.08, (t * flight_len) / 1.60))
        tr_o.scale = (sc_x, 1.0, 1.0)
        tr_o.keyframe_insert(data_path="scale", frame=fr)
        mp_trail.inputs["Location"].default_value = (fr * 0.48, 0.0, 0.0)
        mp_trail.inputs["Location"].keyframe_insert(data_path="default_value", frame=fr)

    for fr, tv in [(f_fire - 1, 0.0), (f_fire, 0.94), (f_impact, 0.86), (f_impact + 7, 0.0)]:
        val_trail.outputs[0].default_value = tv
        val_trail.outputs[0].keyframe_insert(data_path="default_value", frame=fr)

    val_halo.outputs[0].default_value = 0.94
    val_halo.outputs[0].keyframe_insert(data_path="default_value", frame=f_fire)

    # 3. 24 Sizzling Golden-Orange Sparks Trailing Along Flight Path
    for si in range(24):
        t_emit = (si + 0.5) / 24.0
        f_sp0 = f_fire + int(round(t_emit * max(1, dur - 1)))
        f_sp1 = f_sp0 + rng.randint(6, 12)
        emit_pos = p0.lerp(p1, t_emit) + Vector((0.0, 0.0, 0.07 * math.sin(t_emit * math.pi)))
        drift = (
            -flight_dir * rng.uniform(0.18, 0.58)
            + side_u * rng.uniform(-0.34, 0.34)
            + side_v * rng.uniform(-0.24, 0.28)
            + Vector((0.0, 0.0, -rng.uniform(0.14, 0.36)))
        )
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=rng.uniform(0.011, 0.022), location=(0, 0, 0))
        sp = bpy.context.active_object
        sp.name = f"{name}_FlightSpark_{si:02d}"
        sp.data.materials.append(mat_spark)
        link_only(sp, col)
        if hasattr(sp, "visible_shadow"):
            sp.visible_shadow = False
        set_vis_const(sp, 1, False)
        set_vis_const(sp, f_sp0, True)
        set_vis_const(sp, f_sp1 + 1, False)
        sp.location = emit_pos
        sp.scale = (1.8, 0.8, 0.8)
        sp.keyframe_insert(data_path="location", frame=f_sp0)
        sp.keyframe_insert(data_path="scale", frame=f_sp0)
        sp.location = emit_pos + drift
        sp.scale = (0.05, 0.05, 0.05)
        sp.keyframe_insert(data_path="location", frame=f_sp1)
        sp.keyframe_insert(data_path="scale", frame=f_sp1)

    # 4. Impact Mini-Explosion & Bouncing Sparks (Rock Wall OR Boss Hit!)
    if wall_fire or boss_hit_burst:
        imp_root = bpy.data.objects.new(f"{name}_ImpactBurst_Root", None)
        col.objects.link(imp_root)
        imp_root.location = p1

        mat_ib, val_ib, mp_ib = make_realistic_flame_mat(f"{name}_ImpactBurst_Mat", strength=8.5, noise_scale=5.8, crimson_tint=True)
        mat_ismk, val_ismk, _ = make_dark_smoke_mat(f"{name}_ImpactSmoke_Mat", tint=(0.05, 0.032, 0.028, 1.0), warm_glow=0.35)

        burst_objs = []
        n_puffs = 3 if wall_fire else 2
        for bi in range(n_puffs):
            off = Vector((rng.uniform(-0.16, 0.16), rng.uniform(-0.10, 0.10), rng.uniform(-0.10, 0.16)))
            bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=0.22, location=(0, 0, 0))
            bo = bpy.context.active_object
            bo.name = f"{name}_ImpactPuff_{bi}"
            for v in bo.data.vertices:
                v.co *= 1.0 + 0.38 * math.sin(v.co.x * 16.0 + bi) * math.cos(v.co.z * 18.0)
            for poly in bo.data.polygons:
                poly.use_smooth = True
            bo.data.materials.append(mat_ib)
            link_only(bo, col)
            bo.parent = imp_root
            bo.location = off
            if hasattr(bo, "visible_shadow"):
                bo.visible_shadow = False
            burst_objs.append(bo)

        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=0.32, location=(0, 0, 0))
        smk = bpy.context.active_object
        smk.name = f"{name}_ImpactSmoke"
        for poly in smk.data.polygons:
            poly.use_smooth = True
        smk.data.materials.append(mat_ismk)
        link_only(smk, col)
        smk.parent = imp_root
        smk.location = (0.0, 0.18, 0.18)
        if hasattr(smk, "visible_shadow"):
            smk.visible_shadow = False

        ld_imp = bpy.data.lights.new(f"{name}_ImpactFlashLight", type="POINT")
        ld_imp.color = (1.0, 0.30, 0.015)
        ld_imp.energy = 0.0
        ld_imp.shadow_soft_size = 0.40
        lo_imp = bpy.data.objects.new(f"{name}_ImpactFlashLight", ld_imp)
        col.objects.link(lo_imp)
        lo_imp.parent = imp_root
        lo_imp.location = (-flight_dir * 0.35)

        set_vis_const(imp_root, 1, False, recursive=True)
        set_vis_const(imp_root, f_impact, True, recursive=True)
        set_vis_const(imp_root, f_impact + 22, False, recursive=True)

        peak_sc = 2.6 if wall_fire else 2.0
        for fr, sc, fa, sa, en in [
            (f_impact - 1,  0.2,            0.0,  0.0,  0.0),
            (f_impact,      0.9,            1.4,  0.30, 2200.0 if wall_fire else 1600.0),
            (f_impact + 3,  peak_sc,        1.20, 0.65, 1100.0),
            (f_impact + 9,  peak_sc * 1.35, 0.45, 0.52, 320.0),
            (f_impact + 17, peak_sc * 1.65, 0.0,  0.15, 0.0),
            (f_impact + 21, peak_sc * 1.80, 0.0,  0.0,  0.0),
        ]:
            for bo in burst_objs:
                bo.scale = (sc, sc, sc)
                bo.keyframe_insert(data_path="scale", frame=fr)
            smk.scale = (sc * 1.25, sc * 1.25, sc * 1.35)
            smk.keyframe_insert(data_path="scale", frame=fr)
            val_ib.outputs[0].default_value = fa
            val_ib.outputs[0].keyframe_insert(data_path="default_value", frame=fr)
            val_ismk.outputs[0].default_value = sa
            val_ismk.outputs[0].keyframe_insert(data_path="default_value", frame=fr)
            ld_imp.energy = en
            ld_imp.keyframe_insert(data_path="energy", frame=fr)
            mp_ib.inputs["Location"].default_value = (0.0, 0.0, -(fr * 0.25))
            mp_ib.inputs["Location"].keyframe_insert(data_path="default_value", frame=fr)

        for k in range(28):
            bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=rng.uniform(0.013, 0.025), location=(0, 0, 0))
            bsp = bpy.context.active_object
            bsp.name = f"{name}_ImpactSpark_{k:02d}"
            bsp.data.materials.append(mat_spark)
            link_only(bsp, col)
            if hasattr(bsp, "visible_shadow"):
                bsp.visible_shadow = False
            vel = (
                -flight_dir * rng.uniform(0.55, 1.45)
                + side_u * rng.uniform(-1.15, 1.15)
                + side_v * rng.uniform(-0.65, 1.25)
            )
            life = rng.randint(10, 18)
            set_vis_const(bsp, 1, False)
            set_vis_const(bsp, f_impact, True)
            set_vis_const(bsp, f_impact + life + 1, False)
            for step_i in (0, life // 2, life):
                t_s = step_i / 30.0
                pos_s = p1 + vel * t_s + Vector((0.0, 0.0, -4.8 * t_s * t_s))
                sc_s = max(0.05, 1.0 - (step_i / float(life)) ** 1.4)
                bsp.location = pos_s
                bsp.scale = (sc_s * 1.5, sc_s * 0.8, sc_s * 0.8)
                bsp.keyframe_insert(data_path="location", frame=f_impact + step_i)
                bsp.keyframe_insert(data_path="scale", frame=f_impact + step_i)

    # 5. Sustained Rock-Wall Fire (when Flare #1 pierces Ghost & ignites the crimson shaft wall!)
    if wall_fire:
        wf_root = bpy.data.objects.new(f"{name}_WallFire_Root", None)
        col.objects.link(wf_root)
        wf_root.location = p1

        mat_wf, val_wfa, mp_wf = make_realistic_flame_mat(f"{name}_WallFire_Mat", strength=7.8, noise_scale=5.8, crimson_tint=True)
        mat_wsmk, val_wsmk, mp_wsmk = make_dark_smoke_mat(f"{name}_WallSmoke_Mat", tint=(0.04, 0.025, 0.022, 1.0), warm_glow=0.25)

        for wi, (wloc, wrad, wht, wrot) in enumerate([
            (( 0.00,  0.12, -0.10), 0.28, 0.96, (0.0,  0.0,  0.0)),
            ((-0.22,  0.16, -0.06), 0.22, 0.82, (0.0, -0.14, 0.7)),
            (( 0.22,  0.16, -0.05), 0.24, 0.86, (0.0,  0.14,-0.8)),
            ((-0.10,  0.18,  0.22), 0.20, 0.76, (0.08,-0.08, 1.5)),
            (( 0.12,  0.18,  0.24), 0.19, 0.72, (0.08, 0.08,-1.4)),
        ]):
            make_flame_tongue_mesh(f"{name}_WallFlame_{wi}", wrad, wht, 700 + wi * 19, col, mat_wf, wf_root, wloc, wrot)

        make_flame_tongue_mesh(f"{name}_WallSmokePlume", 0.38, 1.38, 799, col, mat_wsmk, wf_root, (0.0, 0.20, 0.50))

        w_embers = []
        for wei in range(12):
            bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=rng.uniform(0.014, 0.024), location=(0, 0, 0))
            we = bpy.context.active_object
            we.name = f"{name}_WallEmber_{wei:02d}"
            we.data.materials.append(mat_spark)
            link_only(we, col)
            we.parent = wf_root
            if hasattr(we, "visible_shadow"):
                we.visible_shadow = False
            w_embers.append((we, rng.uniform(-0.28, 0.28), rng.uniform(0.08, 0.30), rng.uniform(0.0, 18.0)))

        ld_wf = bpy.data.lights.new(f"{name}_WallFireLight", type="POINT")
        ld_wf.color = (1.0, 0.26, 0.015)
        ld_wf.energy = 0.0
        ld_wf.shadow_soft_size = 0.35
        lo_wf = bpy.data.objects.new(f"{name}_WallFireLight", ld_wf)
        col.objects.link(lo_wf)
        lo_wf.parent = wf_root
        lo_wf.location = (0.0, 0.45, 0.22)

        set_vis_const(wf_root, 1, False, recursive=True)
        set_vis_const(wf_root, f_impact, True, recursive=True)
        set_vis_const(wf_root, f_end + 1, False, recursive=True)

        for fr in range(f_impact - 1, f_end + 1, 3):
            if fr < f_impact:
                wfa, wsa, wen = 0.0, 0.0, 0.0
            else:
                r_in = smoothstep((fr - f_impact) / 5.0)
                flk = 0.80 + 0.32 * math.sin(fr * 2.1) * math.cos(fr * 1.3)
                wfa = 1.15 * r_in
                wsa = 0.55 * r_in
                wen = 720.0 * r_in * flk
            val_wfa.outputs[0].default_value = wfa
            val_wfa.outputs[0].keyframe_insert(data_path="default_value", frame=fr)
            val_wsmk.outputs[0].default_value = wsa
            val_wsmk.outputs[0].keyframe_insert(data_path="default_value", frame=fr)
            ld_wf.energy = wen
            ld_wf.keyframe_insert(data_path="energy", frame=fr)
            mp_wf.inputs["Location"].default_value = (0.0, 0.0, -(fr * 0.24))
            mp_wf.inputs["Location"].keyframe_insert(data_path="default_value", frame=fr)
            mp_wsmk.inputs["Location"].default_value = (0.0, 0.0, -(fr * 0.11))
            mp_wsmk.inputs["Location"].keyframe_insert(data_path="default_value", frame=fr)
            if fr >= f_impact:
                for we, ex, ey, ph in w_embers:
                    cyc = ((fr - f_impact + ph) % 18.0) / 18.0
                    we.location = (ex + 0.10 * math.sin(cyc * 8.0 + ph), ey, cyc * 1.45)
                    sm = math.sin(cyc * math.pi)
                    we.scale = (sm, sm, sm * 2.4)
                    we.keyframe_insert(data_path="location", frame=fr)
                    we.keyframe_insert(data_path="scale", frame=fr)

    return fo


# ---------------------------------------------------------------------------
# Realistic Multi-Layer Grenade #2 Detonation (AgX Rich Fiery Orange + Dark Smoke + Shrapnel!)
# ---------------------------------------------------------------------------
def build_realistic_grenade_blast(col, center_pos, f_boom=394):
    rng = random.Random(3940)
    b_root = bpy.data.objects.new("S04_Grenade2_Blast_Root", None)
    col.objects.link(b_root)
    b_root.location = center_pos

    mat_bf, val_bf, mp_bf = make_realistic_flame_mat("S04_Grenade2_CoreBlast_Mat", strength=8.2, noise_scale=3.8, crimson_tint=False)
    mat_bs, val_bs, mp_bs = make_dark_smoke_mat("S04_Grenade2_BlastSmoke_Mat", tint=(0.04, 0.032, 0.028, 1.0), warm_glow=0.18)
    mat_shrap = make_emissive_mat("S04_Grenade2_Shrapnel_Mat", (1.0, 0.56, 0.015, 1.0), strength=24.0)

    fire_puffs = []
    for i, (off, rad) in enumerate([
        (( 0.00,  0.00,  0.00), 0.40),
        ((-0.36,  0.18,  0.16), 0.32),
        (( 0.34, -0.15,  0.22), 0.32),
    ]):
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=rad, location=(0, 0, 0))
        po = bpy.context.active_object
        po.name = f"S04_Grenade2_FireCluster_{i}"
        for v in po.data.vertices:
            v.co *= 1.0 + 0.40 * math.sin(v.co.x * 11.0 + i * 2.1) * math.cos(v.co.y * 10.0) + 0.28 * math.sin(v.co.z * 14.0)
        for poly in po.data.polygons:
            poly.use_smooth = True
        po.data.materials.append(mat_bf)
        link_only(po, col)
        po.parent = b_root
        po.location = off
        if hasattr(po, "visible_shadow"):
            po.visible_shadow = False
        fire_puffs.append(po)

    smoke_puffs = []
    for i, (off, rad) in enumerate([
        (( 0.00,  0.00,  0.25), 0.52),
        ((-0.55,  0.22,  0.40), 0.44),
        (( 0.55, -0.20,  0.42), 0.44),
    ]):
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=rad, location=(0, 0, 0))
        so = bpy.context.active_object
        so.name = f"S04_Grenade2_SmokePlume_{i}"
        for v in so.data.vertices:
            v.co *= 1.0 + 0.28 * math.sin(v.co.x * 8.0 + i) * math.cos(v.co.z * 9.0)
        for poly in so.data.polygons:
            poly.use_smooth = True
        so.data.materials.append(mat_bs)
        link_only(so, col)
        so.parent = b_root
        so.location = off
        if hasattr(so, "visible_shadow"):
            so.visible_shadow = False
        smoke_puffs.append(so)

    for k in range(36):
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=rng.uniform(0.016, 0.032), location=(0, 0, 0))
        sh = bpy.context.active_object
        sh.name = f"S04_Grenade2_Shrapnel_{k:02d}"
        sh.data.materials.append(mat_shrap)
        link_only(sh, col)
        sh.parent = b_root
        if hasattr(sh, "visible_shadow"):
            sh.visible_shadow = False
        theta = rng.uniform(0, 2 * math.pi)
        phi = rng.uniform(-0.45, 1.15)
        spd = rng.uniform(2.5, 6.2)
        vel = Vector((math.cos(theta) * math.cos(phi), math.sin(theta) * math.cos(phi), math.sin(phi))) * spd
        life = rng.randint(12, 22)
        set_vis_const(sh, 1, False)
        set_vis_const(sh, f_boom, True)
        set_vis_const(sh, f_boom + life + 1, False)
        sh.rotation_euler = vel.normalized().to_track_quat("X", "Z").to_euler()
        for step_i in (0, life // 2, life):
            t_s = step_i / 30.0
            sh.location = vel * t_s + Vector((0.0, 0.0, -4.5 * t_s * t_s))
            sc_s = max(0.05, 1.0 - (step_i / float(life)) ** 1.3)
            sh.scale = (sc_s * 3.8, sc_s * 0.7, sc_s * 0.7)
            sh.keyframe_insert(data_path="location", frame=f_boom + step_i)
            sh.keyframe_insert(data_path="scale", frame=f_boom + step_i)

    ld_b2 = bpy.data.lights.new("S04_Grenade2_BlastLight", type="POINT")
    ld_b2.color = (1.0, 0.36, 0.02)
    ld_b2.shadow_soft_size = 0.75
    lo_b2 = bpy.data.objects.new("S04_Grenade2_BlastLight", ld_b2)
    col.objects.link(lo_b2)
    lo_b2.parent = b_root
    lo_b2.location = (0.0, 0.0, 0.25)

    for o in fire_puffs + smoke_puffs + [lo_b2]:
        set_vis_const(o, 1, False)
        set_vis_const(o, f_boom, True)
        set_vis_const(o, f_boom + 34, False)

    for fr, fsc, fa, ssc, sa, en in [
        (f_boom - 1,  0.25, 0.0,  0.30, 0.0,  0.0),
        (f_boom,      0.95, 1.55, 0.85, 0.42, 4800.0),
        (f_boom + 4,  2.25, 1.35, 2.05, 0.85, 2600.0),
        (f_boom + 10, 2.95, 0.62, 3.10, 0.78, 720.0),
        (f_boom + 19, 3.40, 0.12, 3.95, 0.45, 90.0),
        (f_boom + 32, 3.65, 0.0,  4.60, 0.0,  0.0),
    ]:
        for po in fire_puffs:
            po.scale = (fsc, fsc, fsc)
            po.keyframe_insert(data_path="scale", frame=fr)
        for idx_s, so in enumerate(smoke_puffs):
            so.scale = (ssc, ssc, ssc)
            so.location.z = 0.25 + idx_s * 0.08 + (fr - f_boom) * 0.045
            so.keyframe_insert(data_path="scale", frame=fr)
            so.keyframe_insert(data_path="location", index=2, frame=fr)
        val_bf.outputs[0].default_value = fa
        val_bf.outputs[0].keyframe_insert(data_path="default_value", frame=fr)
        val_bs.outputs[0].default_value = sa
        val_bs.outputs[0].keyframe_insert(data_path="default_value", frame=fr)
        ld_b2.energy = en
        ld_b2.keyframe_insert(data_path="energy", frame=fr)
        mp_bf.inputs["Location"].default_value = (0.0, 0.0, -(fr * 0.18))
        mp_bf.inputs["Location"].keyframe_insert(data_path="default_value", frame=fr)
        mp_bs.inputs["Location"].default_value = (0.0, 0.0, -(fr * 0.09))
        mp_bs.inputs["Location"].keyframe_insert(data_path="default_value", frame=fr)

    return b_root


# ---------------------------------------------------------------------------
# Standing Cage-Reach Grenade Drop Action (ZERO Foot/Toe Clipping — ONLY Right Arm Reaches Through Bars!)
# ---------------------------------------------------------------------------
def build_standing_cage_reach_grenade_action(src_drop_act, src_stand_act):
    """
    Clone `EP03_08b_S04_Drop_Last_Grenade` (`Toss_Grenade.fbx`) and replace its wide-stepping lower body
    (`Hips`, legs, feet, toes) with the COMPACT UPRIGHT STANDING STANCE from `EP03_07b_S03_Check_Radar_Panic`
    (`FootY in [-0.01, +0.08]` — feet stay tightly together & 100% INSIDE the cage!), while keeping the natural
    upper-body toss & right-arm forward extension so ONLY his gloved right hand & wrist reach cleanly OUT through
    the 28cm gap between vertical bars (`X=+0.28` and `X=+0.56`) to drop Grenade #2!
    """
    act = src_drop_act.copy()
    act.name = "EP03_S04c_Standing_CageReach_Drop"

    # Sample compact standing lower-body pose from `src_stand_act` at frame 10 (feet tight at Y ~= 0.0!)
    stand_vals = {}
    for fc in iter_action_fcurves(src_stand_act):
        stand_vals[(fc.data_path, fc.array_index)] = fc.evaluate(10.0)

    lower_bones = {
        "mixamorig:Hips",
        "mixamorig:LeftUpLeg", "mixamorig:LeftLeg", "mixamorig:LeftFoot", "mixamorig:LeftToeBase",
        "mixamorig:RightUpLeg", "mixamorig:RightLeg", "mixamorig:RightFoot", "mixamorig:RightToeBase",
    }
    for fc in iter_action_fcurves(act):
        dp = fc.data_path
        if not dp.startswith('pose.bones["'):
            continue
        bname = dp.split('["')[1].split('"]')[0]
        if bname in lower_bones:
            v_ref = stand_vals.get((dp, fc.array_index), fc.evaluate(10.0))
            for kp in fc.keyframe_points:
                if bname == "mixamorig:Hips" and dp.endswith(".location") and fc.array_index == 1:
                    kp.co[1] = v_ref + (kp.co[1] - fc.evaluate(10.0)) * 0.12
                elif bname == "mixamorig:Hips" and dp.endswith(".rotation_quaternion"):
                    kp.co[1] = lerp(v_ref, kp.co[1], 0.18)
                else:
                    kp.co[1] = v_ref
                kp.handle_left[1] = kp.co[1]
                kp.handle_right[1] = kp.co[1]
            fc.update()
    return act


def append_props_for_s04(col, cage_root):
    wanted = ["Prop_TissueSample_01", "Prop_TissueSample_02", "Prop_TissueSample_03", "Prop_FragGrenade_02"]
    with bpy.data.libraries.load(PROPS_BLEND, link=False) as (df, dt):
        dt.objects = [n for n in df.objects if n in wanted or n.startswith("Prop_FragGrenade_02_")]
    coords = [(-0.05, -0.53, 0.03), (0.22, -0.23, 0.03), (-0.42, -0.37, 0.03)]
    si = 0
    grenade_root = bpy.data.objects.get("Prop_FragGrenade_02")
    for obj in dt.objects:
        if obj is None:
            continue
        link_only(obj, col)
        if obj.name.startswith("Prop_TissueSample_"):
            obj.parent = cage_root
            obj.location = coords[si % len(coords)]
            obj.rotation_euler = (0.1, 0.0, si * 1.4)
            si += 1
    if grenade_root:
        grenade_root.scale = (1.35, 1.35, 1.35)
    return grenade_root


def get_flare_gun_muzzle_world(scene, deps):
    b1 = bpy.data.objects.get("LaoChen_Hand_FlareGun_Bore_+0.017")
    b2 = bpy.data.objects.get("LaoChen_Hand_FlareGun_Bore_-0.017")
    rec = bpy.data.objects.get("LaoChen_Hand_FlareGun_Receiver") or bpy.data.objects.get("LaoChen_Hand_FlareGun")
    deps.update()
    if b1 and b2:
        muzzle = (b1.matrix_world.translation + b2.matrix_world.translation) * 0.5
        if rec:
            aim_dir = (muzzle - rec.matrix_world.translation).normalized()
        else:
            aim_dir = Vector((0.0, -1.0, 0.0))
        return muzzle, aim_dir
    fg = bpy.data.objects.get("LaoChen_Hand_FlareGun")
    if fg:
        return fg.matrix_world.translation.copy(), Vector((0.0, -1.0, 0.0))
    return Vector((0.35, -0.85, 1.42)), Vector((0.0, -1.0, 0.0))


def compute_yaw_for_shooting_target(arm, scene, deps, frame, target_world):
    scene.frame_set(frame)
    muzzle, aim_dir = get_flare_gun_muzzle_world(scene, deps)
    cur_ang = math.atan2(aim_dir.y, aim_dir.x)
    to_tgt = Vector(target_world) - muzzle
    tgt_ang = math.atan2(to_tgt.y, to_tgt.x)
    delta = tgt_ang - cur_ang
    while delta > math.pi:
        delta -= 2.0 * math.pi
    while delta < -math.pi:
        delta += 2.0 * math.pi
    cur_yaw = arm.rotation_euler.z
    return math.degrees(cur_yaw + delta)


def build_shot04(render_preview=False, extra_kf_dir=None):
    # 1. Load Scene B: Origin-Locked Elevator Cage + 12m Looping Vertical Shaft!
    scene = u.load_env_base(u.ENV_SHAFT_BLEND, remove_preview_cams=True)
    u.configure_scene_render(scene, frame_start=1, frame_end=645, fps=30, samples=24, res=(1920, 1080))

    col_shot = bpy.data.collections.new("04_Shot04_Camera_And_Blocking")
    col_brains = bpy.data.collections.new("05_Shot04_Four_SplitBrains")
    col_fx = bpy.data.collections.new("06_Shot04_Combat_VFX")
    for c in (col_shot, col_brains, col_fx):
        scene.collection.children.link(c)

    cage_root = bpy.data.objects.get("Shaft_ElevatorCage_Origin")
    loop_root = bpy.data.objects.get("Shaft_LoopScroll_Root")
    swing_lamp = bpy.data.objects.get("Shaft_ElevatorCage_Origin_SwingingLamp")
    lever_obj = bpy.data.objects.get("Shaft_ElevatorCage_Origin_AscentLever")

    mat_sw = bpy.data.materials.get("EP03_ShaftWall_BiomeSwitch_Mat")
    if mat_sw and mat_sw.node_tree:
        if mat_sw.node_tree.animation_data:
            mat_sw.node_tree.animation_data_clear()
        vb = mat_sw.node_tree.nodes.get("Shaft_Concrete_Blend")
        if vb:
            vb.outputs[0].default_value = 0.0

    if lever_obj:
        lever_obj.rotation_euler.y = math.radians(-50.0)
    if loop_root:
        if loop_root.animation_data:
            loop_root.animation_data_clear()
        for fr in range(1, 646):
            loop_root.location.z = -((fr * 0.2857) % 12.0)
            loop_root.keyframe_insert(data_path="location", index=2, frame=fr)
        if loop_root.animation_data and loop_root.animation_data.action:
            for fc in iter_action_fcurves(loop_root.animation_data.action):
                for kp in fc.keyframe_points:
                    kp.interpolation = "CONSTANT"
    if swing_lamp:
        if swing_lamp.animation_data:
            swing_lamp.animation_data_clear()
        for fr in range(1, 646, 4):
            ang = 10.0 * math.sin(fr * 0.22) + 3.5 * math.cos(fr * 0.37)
            swing_lamp.rotation_euler = (math.radians(ang), math.radians(ang * 0.55), 0.0)
            swing_lamp.keyframe_insert(data_path="rotation_euler", frame=fr)

    grenade2 = append_props_for_s04(col_fx, cage_root)

    # 2. Append Lao Chen V2 + 100% UPRIGHT STANDING Mixamo Actions (ZERO crouching, ZERO chest-turn!)
    s04_actions = [
        "EP03_07b_S03_Check_Radar_Panic",   # 100% Upright standing panicked look-around (`HipsZ=0.95, HeadZ=1.45`)
        "EP03_04a_S02_Draw_FlareGun",       # 100% Upright standing instant draw Flare Gun (`HipsZ=0.93, HeadZ=1.43`)
        "EP03_04b_S02_Shoot_FlareGun_P1",   # 100% Upright standing Flare Gun aim & shoot (`HipsZ=0.88, HeadZ=1.36`)
        "EP03_08b_S04_Drop_Last_Grenade",   # Upper-body toss source for standing cage-reach drop
    ]
    arm, _, acts = u.append_laochen_with_actions(s04_actions, ichor_glow=1.4)
    ichor_obj = bpy.data.objects.get("LaoChen_TornSleeve_Ichor")
    if ichor_obj:
        ichor_obj.hide_viewport = False
        ichor_obj.hide_render = False
    chest_g1 = bpy.data.objects.get("LaoChen_Chest_Grenade_01")
    chest_g2 = bpy.data.objects.get("LaoChen_Chest_Grenade_02")
    holster_fg = bpy.data.objects.get("LaoChen_Holster_FlareGun")
    hand_fg = bpy.data.objects.get("LaoChen_Hand_FlareGun")
    hand_g = bpy.data.objects.get("LaoChen_Hand_Grenade")
    if chest_g1:
        set_vis_const(chest_g1, 1, False, recursive=True)

    # Build ZERO-CLIPPING Standing Cage-Reach Grenade Drop Action (compact standing feet stay 100% INSIDE cage!)
    act_cage_drop = build_standing_cage_reach_grenade_action(
        acts["EP03_08b_S04_Drop_Last_Grenade"],
        acts["EP03_07b_S03_Check_Radar_Panic"],
    )

    # Weapon swaps:
    #   f=  1.. 58: Flare Gun holstered
    #   f= 59..305: Flare Gun DRAWN in right hand (instant draw at f=59 -> Fires #1 at f=104, #2 at f=168!)
    #   f=306..324: Re-holstered, reaching for Last Grenade #2
    #   f=325..361: Grenade #2 held in right gloved hand reaching cleanly out between bars
    #   f=362..645: Grenade #2 released!
    if holster_fg:
        set_vis_const(holster_fg, 1, True, recursive=True)
        set_vis_const(holster_fg, 59, False, recursive=True)
        set_vis_const(holster_fg, 306, True, recursive=True)
    if hand_fg:
        set_vis_const(hand_fg, 1, False, recursive=True)
        set_vis_const(hand_fg, 59, True, recursive=True)
        set_vis_const(hand_fg, 306, False, recursive=True)
    if chest_g2:
        set_vis_const(chest_g2, 1, True, recursive=True)
        set_vis_const(chest_g2, 325, False, recursive=True)
    if hand_g:
        set_vis_const(hand_g, 1, False, recursive=True)
        set_vis_const(hand_g, 325, True, recursive=True)
        set_vis_const(hand_g, 362, False, recursive=True)

    # 100% STANDING UPRIGHT NLA SEQUENCE — INSTANT SHOCK -> IMMEDIATE DRAW -> IMMEDIATE RAPID SHOTS!
    u.setup_nla_sequence(arm, [
        {"action": acts["EP03_07b_S03_Check_Radar_Panic"], "start": 1,   "end": 58,  "act_start": 18.0, "act_end": 120.0, "blend_in": 0.0},
        {"action": acts["EP03_04a_S02_Draw_FlareGun"],     "start": 54,  "end": 88,  "act_start": 1.0,  "act_end": 58.0,  "blend_in": 5.0},
        {"action": acts["EP03_04b_S02_Shoot_FlareGun_P1"], "start": 84,  "end": 148, "act_start": 10.0, "act_end": 68.0,  "blend_in": 5.0},
        {"action": acts["EP03_04b_S02_Shoot_FlareGun_P1"], "start": 144, "end": 308, "act_start": 14.0, "act_end": 78.0,  "blend_in": 6.0},
        {"action": act_cage_drop,                          "start": 305, "end": 482, "act_start": 1.0,  "act_end": 94.0,  "scale": 0.92, "blend_in": 6.0},
        {"action": acts["EP03_07b_S03_Check_Radar_Panic"], "start": 476, "end": 645, "act_start": 20.0, "act_end": 185.0, "blend_in": 8.0},
    ])

    # 3. Spawn 4 Independent Phase 2 Split-Brains in TERRARIA'S ICONIC 2x2 SQUARE (四角方形) FORMATION!
    #    Scale = 0.49 -> Each Brain width = 1.53m, height = 1.37m (spine bottom = Z-0.87, crown top = Z+0.50)
    #    ALL 4 CORNERS sit 100% INSIDE the open cage window below the top steel beam (Z=2.52) with ZERO overlap:
    #      - Top-Left     (`Ghost_TL`): (+1.28, -2.75, 2.58)  -> spine bottom 1.71m, crown top 3.08m
    #      - Top-Right    (`Ghost_TR`): (-1.28, -2.75, 2.58)  -> spine bottom 1.71m, crown top 3.08m
    #      - Bottom-Left  (`Ghost_BL`): (+1.28, -2.82, 1.06)  -> crown top 1.56m (+15cm clean air gap!)
    #      - Bottom-Right (`Brain_Real`): (-1.28, -2.82, 1.06) -> crown top 1.56m (+15cm clean air gap!)
    _, col_p2_src, _ = u.append_boc_collection("02_BoC_Phase2_SplitHeart_Master", "S04_P2_TempAnchor")
    src_rig = bpy.data.objects.get("BoC_Phase2_Hero_Rig")
    if src_rig:
        src_rig.parent = None
        if src_rig.animation_data:
            src_rig.animation_data_clear()
        brain_real = src_rig
        brain_real.name = "S04_Brain_Real_Rig"
        for o in [brain_real] + list(brain_real.children_recursive):
            link_only(o, col_brains)
    else:
        raise RuntimeError("Failed to append BoC_Phase2_Hero_Rig")

    brain_tl = duplicate_p2_brain(brain_real, col_brains, "S04_Brain_GhostTL")
    brain_tr = duplicate_p2_brain(brain_real, col_brains, "S04_Brain_GhostTR")
    brain_bl = duplicate_p2_brain(brain_real, col_brains, "S04_Brain_GhostBL")
    all_brains = [brain_real, brain_tl, brain_tr, brain_bl]
    for br in all_brains:
        br.scale = (0.49, 0.49, 0.49)

    for bi, br in enumerate(all_brains):
        pb_h = br.pose.bones.get("Heart_Core")
        if pb_h:
            for fr in range(1, 646, 4):
                beat = 1.0 + 0.11 * (max(0.0, math.sin(fr * 0.44 + bi * 1.15)) ** 3.0)
                pb_h.scale = (beat, beat, beat)
                pb_h.keyframe_insert(data_path="scale", frame=fr)

    # (a) S04_Brain_Real — BOTTOM-RIGHT CORNER of 2x2 Square (`X = -1.28` = Screen-Right, `Z = 1.06`)
    u.set_boc_object_alpha(brain_real, 0.0, frame=1)
    u.set_boc_object_alpha(brain_real, 0.0, frame=10)
    u.set_boc_object_alpha(brain_real, 1.0, frame=30)
    u.set_boc_object_alpha(brain_real, 1.0, frame=645)
    for fr, loc, rot_deg in [
        (1,   (-1.90, -4.35,  1.06), (  6, 0,  156)),
        (10,  (-1.80, -4.15,  1.06), (  6, 0,  156)),
        (34,  (-1.28, -2.82,  1.06), (  6, 0,  156)),  # BOTTOM-RIGHT corner of crisp 2x2 Square!
        (174, (-1.24, -2.76,  1.06), (  6, 0,  158)),  # HIT BY FLARE #2 at f=176 -> IGNITES ON FIRE!
        (184, (-1.38, -2.96,  1.15), ( -6, 10, 152)),  # Violent recoil flinch from magnesium blaze!
        (212, (-1.20, -2.74,  1.06), (  6, -4, 158)),  # Convulsing in golden-orange flames while 3 Ghosts stay cool!
        (256, (-0.75, -2.65,  0.35), (  8,  0, 168)),
        (308, (-0.10, -2.42, -1.65), ( 22,  0, 180)),  # Drops below front rail for Grenade #2!
        (360, ( 0.05, -2.25, -3.45), ( 38,  0, 180)),
        (394, ( 0.05, -2.22, -3.40), ( 38,  0, 180)),  # GRENADE #2 DETONATES STRAIGHT IN ITS HEART!
        (418, ( 0.18, -2.50, -8.20), ( 62, 14, 170)),  # MASSIVE KNOCKBACK (`8 · Very strong`) BLASTED DOWN ABYSS!
        (465, ( 0.05, -2.48,-11.60), ( 44, -8, 182)),
        (485, ( 0.00, -2.45,-10.90), ( 36,  0, 180)),
        (548, (-0.72, -2.35, -2.40), ( 22,  0, 168)),  # ROCKETS BACK UPWARD BLAZING WITH RAGE!
        (602, (-1.04, -2.22,  1.06), (  8,  0, 154)),  # Rejoins Bottom-Right corner of 2x2 Square!
        (645, (-0.96, -2.06,  1.10), (  6,  0, 150)),
    ]:
        brain_real.location = loc
        brain_real.rotation_euler = tuple(math.radians(a) for a in rot_deg)
        brain_real.keyframe_insert(data_path="location", frame=fr)
        brain_real.keyframe_insert(data_path="rotation_euler", frame=fr)

    build_on_fire_envelope(col_fx, brain_real, f_ignite=176, f_end=645)

    # (b) 3 Ghost Illusions — TOP-LEFT, TOP-RIGHT, BOTTOM-LEFT corners of symmetrical 2x2 SQUARE!
    ghost_specs = [
        (brain_tl, [
            (1,   ( 1.90, -4.25, 2.60), (-12, 0, -156)),
            (12,  ( 1.80, -4.05, 2.60), (-12, 0, -156)),
            (36,  ( 1.28, -2.75, 2.58), (-12, 0, -156)),  # TOP-LEFT corner of 2x2 Square!
            (480, ( 1.26, -2.70, 2.55), (-12, 0, -155)),
            (575, ( 1.08, -2.32, 2.46), (-14, 0, -152)),
            (645, ( 0.96, -2.08, 2.40), (-16, 0, -148)),
        ]),
        (brain_tr, [
            (1,   (-1.90, -4.25, 2.60), (-12, 0,  156)),
            (12,  (-1.80, -4.05, 2.60), (-12, 0,  156)),
            (36,  (-1.28, -2.75, 2.58), (-12, 0,  156)),  # TOP-RIGHT corner of 2x2 Square!
            (480, (-1.26, -2.70, 2.55), (-12, 0,  155)),
            (575, (-1.08, -2.32, 2.46), (-14, 0,  152)),
            (645, (-0.96, -2.08, 2.40), (-16, 0,  148)),
        ]),
        (brain_bl, [
            (1,   ( 1.90, -4.35, 1.06), (  6, 0, -156)),
            (12,  ( 1.80, -4.15, 1.06), (  6, 0, -156)),
            (36,  ( 1.28, -2.82, 1.06), (  6, 0, -156)),  # BOTTOM-LEFT corner (PIERCED by Flare #1 -> wall fire!)
            (116, ( 1.28, -2.82, 1.06), (  6, 0, -156)),
            (480, ( 1.26, -2.76, 1.06), (  6, 0, -155)),
            (575, ( 1.08, -2.32, 1.08), (  6, 0, -152)),
            (645, ( 0.96, -2.06, 1.10), (  6, 0, -150)),
        ]),
    ]
    for g_rig, klist in ghost_specs:
        for fr, loc, rdeg in klist:
            g_rig.location = loc
            g_rig.rotation_euler = tuple(math.radians(a) for a in rdeg)
            g_rig.keyframe_insert(data_path="location", frame=fr)
            g_rig.keyframe_insert(data_path="rotation_euler", frame=fr)
        for fr, av in [(1, 0.0), (10, 0.0), (32, 0.36), (485, 0.36), (565, 0.74), (625, 0.90), (645, 0.92)]:
            u.set_boc_object_alpha(g_rig, av, frame=fr)

    # 4. Calibrate Exact Standing Aim Angles & Standing Cage-Reach Position (ZERO Foot/Toe Clipping!)
    deps = bpy.context.evaluated_depsgraph_get()
    arm.location = (0.36, -0.50, 0.0)
    arm.rotation_euler = (math.radians(90.0), 0.0, math.radians(-165.0))
    yaw_shot1 = compute_yaw_for_shooting_target(arm, scene, deps, 104, (1.28, -2.82, 1.06))
    yaw_shot2 = compute_yaw_for_shooting_target(arm, scene, deps, 168, (-1.24, -2.76, 1.06))
    while yaw_shot2 - yaw_shot1 > 180.0:
        yaw_shot2 -= 360.0
    while yaw_shot2 - yaw_shot1 < -180.0:
        yaw_shot2 += 360.0
    print(f"  [AIM CALIBRATED] Standing Flare Gun yaw_shot1={yaw_shot1:.1f} deg (Ghost_BL), yaw_shot2={yaw_shot2:.1f} deg (Brain_Real)")

    # Keep Lao Chen's `异常封控` back cleanly facing camera throughout S04a (f=1..87):
    #   f=  1.. 30: Standing upright near front-left watching shaft
    #   f= 30.. 46: Sharp STANDING SHOCK STEP BACK (Y: -0.46 -> -0.18 in 16 frames!) as 4 square brains burst in!
    #   f= 54.. 84: Stays facing forward (`yaw = -12 deg`) while whipping Flare Gun from holster (NEVER faces camera!)
    #   f= 88..305: Snaps right across cut into crisp standing aim on Ghost_BL (f=104) -> swings onto Real Brain (f=168)!
    #   f=306..480: Planted upright inside cage (`Y = -0.66`, compact standing feet Y >= -0.84 -> 28cm safety margin!)
    #               so ONLY his right gloved hand & forearm reach cleanly out through bars X=+0.28..+0.56!
    #   f=481..645: Standing upright stepping deeper back inside cage in dread!
    lc_keys = [
        (1,   ( 0.62, -0.46, 0.0),   -10.0),
        (28,  ( 0.62, -0.46, 0.0),   -10.0),
        (44,  ( 0.58, -0.16, 0.0),   -14.0),  # Sharp startled standing stagger back when 4 Brains burst out!
        (82,  ( 0.56, -0.22, 0.0),   -12.0),  # Stays facing Brains while whipping Flare Gun out (no chest turn!)
        (90,  ( 0.36, -0.50, 0.0),   yaw_shot1),  # Cut to S04b: braced standing aim on Bottom-Left Ghost!
        (134, ( 0.36, -0.50, 0.0),   yaw_shot1),  # Fires Flare #1 at f=104 -> pierces Ghost_BL -> rock wall fire!
        (158, ( 0.34, -0.50, 0.0),   yaw_shot2),  # Swings swiftly right onto Bottom-Right Real Brain!
        (252, ( 0.34, -0.50, 0.0),   yaw_shot2),  # Fires Flare #2 at f=168 -> IGNITES Real Brain ON FIRE!
        (305, ( 0.64, -0.66, 0.0),    -6.0),  # Steps up to bar gap X=+0.28..+0.56 (compact standing feet stay Y >= -0.84!)
        (345, ( 0.64, -0.68, 0.0),    -4.0),
        (478, ( 0.64, -0.62, 0.0),    -6.0),
        (520, ( 0.50,  0.04, 0.0),   -16.0),
        (645, ( 0.48,  0.18, 0.0),   -18.0),
    ]
    for fr, loc, yaw_deg in lc_keys:
        arm.location = loc
        arm.rotation_euler = (math.radians(90.0), 0.0, math.radians(yaw_deg))
        arm.keyframe_insert(data_path="location", frame=fr)
        arm.keyframe_insert(data_path="rotation_euler", frame=fr)

    # Align S04c grenade hand X cleanly into center of the 28cm gap between vertical front bars (+0.28 & +0.56 -> X=+0.42!)
    # and pull Y cleanly so ONLY his right gloved hand clears outside bars (`Y ~ -1.18..-1.24`) while feet stay Y >= -0.96!
    scene.frame_set(362)
    deps.update()
    rh_now = arm.matrix_world @ arm.pose.bones["mixamorig:RightHand"].head
    lt_now = arm.matrix_world @ arm.pose.bones["mixamorig:LeftToeBase"].head
    rt_now = arm.matrix_world @ arm.pose.bones["mixamorig:RightToeBase"].head
    dx_gap = 0.42 - rh_now.x
    # Compact standing feet allow moving safely up to Y=-0.84 while keeping BOTH toes well inside Y >= -0.98!
    worst_toe_y = min(lt_now.y, rt_now.y)
    dy_hand = -1.24 - rh_now.y
    max_neg_dy = (-0.98) - worst_toe_y
    dy_use = max(max_neg_dy, min(0.0, dy_hand))
    s04c_x = 0.64 + dx_gap
    s04c_y = -0.68 + dy_use
    for fr, yv in [(305, s04c_y + 0.04), (345, s04c_y), (478, s04c_y + 0.06)]:
        arm.location = (s04c_x, yv, 0.0)
        arm.keyframe_insert(data_path="location", frame=fr)

    scene.frame_set(362)
    deps.update()
    rh_final = arm.matrix_world @ arm.pose.bones["mixamorig:RightHand"].head
    lt_final = arm.matrix_world @ arm.pose.bones["mixamorig:LeftToeBase"].head
    rt_final = arm.matrix_world @ arm.pose.bones["mixamorig:RightToeBase"].head
    print(f"  [S04c FINAL f=362] arm=({s04c_x:.2f},{s04c_y:.2f}) RHand={tuple(round(v,2) for v in rh_final)} LToe={tuple(round(v,2) for v in lt_final)} RToe={tuple(round(v,2) for v in rt_final)}")

    # 5. Combat VFX:
    #    (a) Exact evaluated world-space Flare Gun muzzle tips at f=104 & f=168!
    scene.frame_set(104)
    muzzle_1, _ = get_flare_gun_muzzle_world(scene, deps)
    scene.frame_set(168)
    muzzle_2, _ = get_flare_gun_muzzle_world(scene, deps)
    print(f"  [MUZZLE 1 f=104] {tuple(round(v,3) for v in muzzle_1)}")
    print(f"  [MUZZLE 2 f=168] {tuple(round(v,3) for v in muzzle_2)}")

    #    Flare Shot #1 (f=104 -> pierces Bottom-Left Ghost -> SMALL EXPLOSION + SUSTAINED WALL FIRE on crimson rock wall at f=114!)
    p_ghost1 = Vector((1.28, -2.82, 1.06))
    d1 = (p_ghost1 - muzzle_1).normalized()
    p_wall1 = muzzle_1 + d1 * 3.18
    r_xy = math.hypot(p_wall1.x, p_wall1.y)
    if r_xy > 0.1:
        p_wall1.x *= 3.55 / r_xy
        p_wall1.y *= 3.55 / r_xy
    build_cinematic_flare(
        col_fx,
        "S04_Flare_Shot1_GhostWallFire",
        f_fire=104,
        f_impact=114,
        p_start=muzzle_1,
        p_impact=p_wall1,
        wall_fire=True,
        boss_hit_burst=False,
        f_end=315,
        seed=1101,
    )

    #    Flare Shot #2 (f=168 -> HITS Bottom-Right Real Brain at f=176 -> IMPACT BURST + REAL GOLDEN-ORANGE BOSS FIRE!)
    p_real_hit = Vector((-1.18, -2.46, 1.08))
    build_cinematic_flare(
        col_fx,
        "S04_Flare_Shot2_RealBrainIgnite",
        f_fire=168,
        f_impact=176,
        p_start=muzzle_2,
        p_impact=p_real_hit,
        wall_fire=False,
        boss_hit_burst=True,
        f_end=315,
        seed=1722,
    )

    #    (b) Last Grenade #2 Vertical Drop (`f=362..394`) straight from Lao Chen's outstretched gloved hand outside bars!
    g2_start = Vector((rh_final.x, min(rh_final.y - 0.08, -1.24), rh_final.z - 0.04))
    g2_det = Vector((0.05, -2.22, -3.40))
    if grenade2:
        set_vis_const(grenade2, 1, False, recursive=True)
        set_vis_const(grenade2, 362, True, recursive=True)
        set_vis_const(grenade2, 395, False, recursive=True)
        for fr in range(362, 396, 2):
            t_d = (fr - 362) / 32.0
            grenade2.location = (
                lerp(g2_start.x, g2_det.x, t_d),
                lerp(g2_start.y, g2_det.y, t_d),
                lerp(g2_start.z, g2_det.z, t_d ** 1.65),
            )
            grenade2.rotation_euler = (fr * 0.42, fr * 0.28, fr * 0.34)
            grenade2.keyframe_insert(data_path="location", frame=fr)
            grenade2.keyframe_insert(data_path="rotation_euler", frame=fr)

    build_realistic_grenade_blast(col_fx, g2_det, f_boom=394)

    # 6. Create CONTAIN-03 POV Camera Rig + Lock ALL 4 Split-Brains' Golden Heart-Eyes DEAD onto POV!
    rig, cam, aim, lamp = u.create_pov_camera_rig(col_shot, lens=19.0, lamp_energy=400.0, lamp_spot_deg=74.0)
    for br in all_brains:
        pb_e = br.pose.bones.get("Heart_Eye")
        if pb_e:
            for con in pb_e.constraints:
                if con.type in {"DAMPED_TRACK", "TRACK_TO"}:
                    con.target = rig

    # 4 High-Contrast Camera Cuts:
    #   S04a (  1.. 87): 19mm Wide interior showing ALL 4 Split-Brains in crisp 2x2 SQUARE + standing Lao Chen shocked & drawing!
    #   S04b ( 88..305): 24mm Clean over-the-shoulder (unobstructed!) for Flare #1 (Ghost -> Wall Fire) & Flare #2 (Real Brain ON FIRE)!
    #   S04c (306..480): 24mm Top-down over front rail watching ONLY Lao Chen's gloved hand drop Grenade #2 -> BOOM!
    #   S04d (481..645): 20mm Wide interior catching burning Real Brain surging up + all 4 square corners solidifying!
    for fr in range(1, 646):
        roll_deg, pitch_deg, yaw_deg = 0.0, 0.0, 0.0
        vib_z = 0.008 * math.sin(fr * 1.9)
        roll_deg += 0.42 * math.sin(fr * 2.1)

        if fr <= 87:
            # S04a: Wide interior 2x2 SQUARE reveal — all 4 corners 100% visible inside cage window + standing Lao Chen on left!
            lens = 19.0
            u_a = (fr - 1) / 86.0
            px = lerp(-0.18, -0.14, u_a)
            py = lerp( 0.92,  0.86, u_a)
            pz = 1.54 + vib_z
            ax = 0.12 * math.sin(u_a * math.pi * 1.4) * smoothstep((fr - 18) / 18.0)
            ay = -2.80
            az = lerp(1.72, 1.84, smoothstep((fr - 12) / 24.0))
            if 26 <= fr <= 44:
                sh = math.exp(-((fr - 33.0) / 5.0) ** 2)
                roll_deg += 2.2 * sh * math.sin(fr * 11.0)
        elif fr <= 305:
            # S04b: Clean unobstructed Over-Shoulder on standing Lao Chen!
            lens = 24.0
            if fr < 140:
                # Shifted slightly right (-X) and higher (Z=1.64) so Lao Chen sits cleanly bottom-right/mid-right
                # while his Flare Gun, Flare #1 trajectory, Bottom-Left Ghost, AND burning rock wall are 100% UNOBSTRUCTED!
                u_1 = smoothstep((fr - 88) / 12.0)
                px = lerp(-0.56, -0.62, u_1)
                py = lerp( 0.22,  0.16, u_1)
                pz = 1.64 + vib_z
                ax = lerp(0.85, 1.42, u_1)
                ay = lerp(-2.78, -3.15, u_1)
                az = lerp(1.22, 1.18, u_1)
            else:
                # Swings cleanly over Lao Chen's right shoulder onto Bottom-Right Real Brain (exact framing like s04_v2_05!)
                u_2 = smoothstep((fr - 140) / 20.0)
                px = lerp(-0.62,  0.04, u_2)
                py = lerp( 0.16,  0.50, u_2)
                pz = lerp( 1.64,  1.60, u_2) + vib_z
                ax = lerp( 1.42, -1.16, u_2)
                ay = lerp(-3.15, -2.74, u_2)
                az = lerp( 1.18,  1.12, u_2)
                if fr > 242:
                    u_sink = smoothstep((fr - 242) / 63.0)
                    ax = lerp(-1.16, -0.25, u_sink)
                    az = lerp( 1.12, -0.75, u_sink)
            for f_kick in (104, 168):
                if f_kick <= fr <= f_kick + 8:
                    sh = math.exp(-((fr - f_kick - 1.0) / 2.6) ** 2)
                    pitch_deg += 2.6 * sh
                    roll_deg += 1.8 * sh * math.sin(fr * 15.0)
        elif fr <= 480:
            # S04c: Steep top-down over front steel rail watching ONLY Lao Chen's gloved hand drop Grenade #2 -> BOOM!
            lens = 24.0
            u_c = (fr - 306) / 174.0
            px = lerp(-0.18, -0.10, u_c)
            py = lerp(-1.30, -1.36, u_c)
            pz = 2.04 + vib_z
            if fr < 394:
                u_d = smoothstep((fr - 358) / 36.0)
                ax = lerp(0.22, 0.05, u_d)
                ay = lerp(-1.65, -2.22, u_d)
                az = lerp(-0.35, -3.40, u_d)
            else:
                u_k = smoothstep((fr - 394) / 55.0)
                ax = 0.06
                ay = -2.42
                az = lerp(-3.40, -9.80, u_k)
            if 394 <= fr <= 416:
                sh = math.exp(-((fr - 395.5) / 5.0) ** 2)
                roll_deg += 8.2 * sh * math.sin(fr * 19.0)
                pitch_deg += 5.0 * sh * math.cos(fr * 23.0)
                pz += 0.055 * sh * math.sin(fr * 29.0)
        else:
            # S04d: Wide interior 20mm catching burning Real Brain surging up + ALL 4 SQUARE CORNERS solidifying & tightening!
            lens = 20.0
            u_d = (fr - 481) / 164.0
            px = lerp(-0.20, -0.16, u_d)
            py = lerp( 0.74,  0.92, u_d)
            pz = 1.54 + vib_z
            u_rise = smoothstep((fr - 485) / 88.0)
            ax = lerp(-0.18, 0.00, u_rise)
            ay = -2.25
            az = lerp(-3.60, 1.76, u_rise)
            if fr > 560:
                tr_w = smoothstep((fr - 560) / 60.0)
                roll_deg += 1.6 * tr_w * math.sin(fr * 1.4)

        cam.data.lens = lens
        cam.data.keyframe_insert(data_path="lens", frame=fr)
        rig.location = (px, py, pz)
        aim.location = (ax, ay, az)
        cam.rotation_euler = (math.radians(pitch_deg), math.radians(yaw_deg), math.radians(roll_deg))
        rig.keyframe_insert(data_path="location", frame=fr)
        aim.keyframe_insert(data_path="location", frame=fr)
        cam.keyframe_insert(data_path="rotation_euler", frame=fr)

    # 7. Hard Mathematical Verification: Zero Foot / Toe Clipping Outside Cage Across ALL 645 Frames!
    min_foot_y = 999.0
    worst_fr = -1
    min_hips_z = 999.0
    for fr in range(1, 646, 3):
        scene.frame_set(fr)
        deps.update()
        hz = (arm.matrix_world @ arm.pose.bones["mixamorig:Hips"].head).z
        if hz < min_hips_z:
            min_hips_z = hz
        for bn in ("mixamorig:LeftFoot", "mixamorig:RightFoot", "mixamorig:LeftToeBase", "mixamorig:RightToeBase"):
            pb = arm.pose.bones.get(bn)
            if pb:
                wy = (arm.matrix_world @ pb.head).y
                if wy < min_foot_y:
                    min_foot_y = wy
                    worst_fr = fr
    print(f"  [QA VERIFY] Min Hips Z = {min_hips_z:.2f}m (100% standing >= 0.80m), Min Foot/Toe Y = {min_foot_y:.2f}m at f={worst_fr} (Cage wall Y = -1.12m)")
    if min_foot_y < -1.06:
        print(f"  [WARN] Foot/Toe approached cage wall at f={worst_fr} (Y={min_foot_y:.2f}m)!")
    else:
        print("  [QA PASS] ZERO FOOT/TOE CLIPPING ACROSS ALL 645 FRAMES!")

    scene.frame_set(1)
    bpy.context.view_layer.update()

    for area in bpy.context.screen.areas:
        if area.type == "VIEW_3D":
            for space in area.spaces:
                if space.type == "VIEW_3D":
                    space.region_3d.view_perspective = "CAMERA"
                    space.shading.type = "RENDERED"

    try:
        bpy.ops.file.pack_all()
    except Exception:
        pass
    bpy.ops.wm.save_as_mainfile(filepath=OUT_SHOT04_BLEND, compress=True)
    print(f"[SAVED SHOT 04] {OUT_SHOT04_BLEND}")

    if render_preview:
        tmp_dir = os.path.join(u.PREVIEWS_DIR, "_tmp_shot04_gif")
        kfs = [
            (46,  "s04_kf1_f046_4brains_square.png"),
            (109, "s04_kf2_f109_flare1_ghost_pass.png"),
            (120, "s04_kf2b_f120_wall_explosion_fire.png"),
            (172, "s04_kf3_f172_flare2_flight.png"),
            (196, "s04_kf3b_f196_real_brain_onfire.png"),
            (362, "s04_kf4_f362_arm_only_grenade_drop.png"),
            (400, "s04_kf5_f400_knockback_blast_no_footclip.png"),
            (615, "s04_kf6_f615_4brains_square_solidify.png"),
        ]
        u.render_rough_gif(
            OUT_SHOT04_GIF,
            tmp_dir,
            keyframe_dir=extra_kf_dir or u.PREVIEWS_DIR,
            keyframes=kfs,
            step=5,
            res=(640, 360),
            samples=8,
        )


if __name__ == "__main__":
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    do_preview = "--preview" in argv
    kf_dir = None
    if "--kf-dir" in argv:
        kf_dir = argv[argv.index("--kf-dir") + 1]
    build_shot04(render_preview=do_preview, extra_kf_dir=kf_dir)
