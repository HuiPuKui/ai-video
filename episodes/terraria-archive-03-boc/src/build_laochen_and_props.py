"""
EP03 Terraria Reality Anomaly Archive #03 — Character (Lao Chen / 异常封控) & Hero Props Builder
Blender: 5.0+ (EEVEE & Cycles compatible)

Outputs (packed & Zstd compressed, ready to double-click preview in Blender):
  1. episodes/terraria-archive-03-boc/laochen_containment_rig.blend
  2. episodes/terraria-archive-03-boc/ep03_props_showcase.blend

Reusable builders exported for actions & environment assembly:
  - build_laochen_rig_in_scene(col, location, rotation)
  - build_double_flare_gun(col, name)
  - build_frag_grenade(col, name)
  - build_crimson_heart_intact(col, name)
  - build_crimson_heart_shattered(col, name)
  - build_crimson_shard(col, name, seed)
  - build_tissue_sample(col, name, seed)
  - build_cracked_yellow_hardhat(col, name, lamp_energy)
  - build_sledgehammer(col, name)
  - build_burnt_dynamite_stub(col, name)
  - build_undertaker_revolver(col, name)
  - build_wall_bioradar_1998(col, name)
"""

import math
import os
import random
import subprocess
import sys
import bpy
import bmesh
from mathutils import Vector, Euler, Matrix

_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
EP_DIR = os.path.dirname(_THIS_DIR)
REPO_ROOT = os.path.dirname(os.path.dirname(EP_DIR))
EP02_SHOT06_BLEND = os.path.join(REPO_ROOT, "episodes", "terraria-archive-02-eow", "shots", "shot06_run_split_blockade.blend")
UI_TEX_DIR = os.path.join(EP_DIR, "assets", "textures", "ep03_ui")
PREVIEW_DIR = os.path.join(EP_DIR, "previews")
MODELS_DIR = os.path.join(EP_DIR, "models")
os.makedirs(MODELS_DIR, exist_ok=True)
OUT_LAOCHEN_BLEND = os.path.join(MODELS_DIR, "laochen_containment_rig.blend")
OUT_PROPS_BLEND = os.path.join(MODELS_DIR, "ep03_props_showcase.blend")

os.makedirs(UI_TEX_DIR, exist_ok=True)
os.makedirs(PREVIEW_DIR, exist_ok=True)


# ==============================================================================
# 0. UTILITIES & MATERIAL HELPERS
# ==============================================================================

def lerp(a, b, t):
    return a + (b - a) * t


def hex_rgba(h, a=1.0):
    h = h.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))
    def lin(c):
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return (lin(r), lin(g), lin(b), a)


def get_bsdf(nt):
    for n in nt.nodes:
        if n.type == 'BSDF_PRINCIPLED':
            return n
    return nt.nodes.new("ShaderNodeBsdfPrincipled")


def link_exclusive(obj, col):
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)


def make_pbr_mat(name, color_hex, roughness=0.45, metallic=0.0, bump_scale=24.0, bump_strength=0.12,
                 emission_hex=None, emission_strength=0.0, coat=0.0, sss=0.0):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name)
    nt = mat.node_tree
    bsdf = get_bsdf(nt)
    bsdf.inputs["Base Color"].default_value = hex_rgba(color_hex)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if coat > 0.0 and "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat
        bsdf.inputs["Coat Roughness"].default_value = 0.16
    if sss > 0.0 and "Subsurface Weight" in bsdf.inputs:
        bsdf.inputs["Subsurface Weight"].default_value = sss
        bsdf.inputs["Subsurface Scale"].default_value = 0.025
        bsdf.inputs["Subsurface Radius"].default_value = (0.9, 0.16, 0.10)
    if emission_hex and emission_strength > 0.0:
        bsdf.inputs["Emission Color"].default_value = hex_rgba(emission_hex)
        bsdf.inputs["Emission Strength"].default_value = emission_strength
    if bump_strength > 0.0:
        tc = nt.nodes.new("ShaderNodeTexCoord")
        ns = nt.nodes.new("ShaderNodeTexNoise")
        ns.inputs["Scale"].default_value = bump_scale
        ns.inputs["Detail"].default_value = 8.0
        ns.inputs["Roughness"].default_value = 0.65
        nt.links.new(tc.outputs["Object"], ns.inputs["Vector"])
        bp = nt.nodes.new("ShaderNodeBump")
        bp.inputs["Strength"].default_value = bump_strength
        bp.inputs["Distance"].default_value = 0.008
        nt.links.new(ns.outputs["Fac"], bp.inputs["Height"])
        nt.links.new(bp.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def ensure_ui_textures():
    """Ensure crisp Chinese PNG textures exist (re-generate via Windows .NET System.Drawing if missing)."""
    stencil_p = os.path.join(UI_TEX_DIR, "laochen_back_stencil.png")
    radar_p = os.path.join(UI_TEX_DIR, "ep03_radar_target_lost.png")
    if not os.path.exists(stencil_p) and sys.platform == "win32":
        ps = (
            "Add-Type -AssemblyName System.Drawing; "
            f"$bmp=New-Object System.Drawing.Bitmap(1024,1024); $g=[System.Drawing.Graphics]::FromImage($bmp); "
            "$g.SmoothingMode='AntiAlias'; $g.TextRenderingHint='AntiAliasGridFit'; "
            "$g.Clear([System.Drawing.Color]::FromArgb(255,196,202,208)); "
            "$bY=New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(255,224,174,24)); "
            "$bK=New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(255,20,22,24)); "
            "$pK=New-Object System.Drawing.Pen([System.Drawing.Color]::FromArgb(255,20,22,24),14); "
            "$g.FillRectangle($bY,70,210,884,560); $g.DrawRectangle($pK,70,210,884,560); "
            "$g.FillRectangle($bK,70,210,884,86); $g.FillRectangle($bK,70,684,884,86); "
            "$sf=New-Object System.Drawing.StringFormat; $sf.Alignment='Center'; $sf.LineAlignment='Center'; "
            "$fTop=New-Object System.Drawing.Font('Microsoft YaHei',34,[System.Drawing.FontStyle]::Bold); "
            "$fMain=New-Object System.Drawing.Font('Microsoft YaHei',132,[System.Drawing.FontStyle]::Bold); "
            "$fSub=New-Object System.Drawing.Font('Consolas',38,[System.Drawing.FontStyle]::Bold); "
            "$g.DrawString('SECTOR-0516 // CONTAIN-03',$fSub,$bY,(New-Object System.Drawing.RectangleF(70,210,884,86)),$sf); "
            "$g.DrawString('异常封控',$fMain,$bK,(New-Object System.Drawing.RectangleF(70,315,884,345)),$sf); "
            "$g.DrawString('井下搜救三组  ·  非作战应急单位',$fTop,$bY,(New-Object System.Drawing.RectangleF(70,684,884,86)),$sf); "
            f"$bmp.Save('{stencil_p}',[System.Drawing.Imaging.ImageFormat]::Png); $g.Dispose(); $bmp.Dispose()"
        )
        subprocess.run(["powershell", "-NoProfile", "-Command", ps], check=False)
    if not os.path.exists(radar_p) and sys.platform == "win32":
        ps = (
            "Add-Type -AssemblyName System.Drawing; "
            "$bmp=New-Object System.Drawing.Bitmap(1024,768); $g=[System.Drawing.Graphics]::FromImage($bmp); "
            "$g.SmoothingMode='AntiAlias'; $g.TextRenderingHint='AntiAliasGridFit'; "
            "$g.Clear([System.Drawing.Color]::FromArgb(255,8,16,12)); "
            "$pGrid=New-Object System.Drawing.Pen([System.Drawing.Color]::FromArgb(100,36,180,80),2); "
            "for($r=75;$r -le 275;$r+=66){$g.DrawEllipse($pGrid,512-$r,392-$r,$r*2,$r*2)}; "
            "$g.DrawLine($pGrid,140,392,884,392); $g.DrawLine($pGrid,512,95,512,688); "
            "$bGreen=New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(255,76,238,124)); "
            "$bRed=New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(255,255,42,36)); "
            "$bDarkRed=New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(236,56,6,8)); "
            "$pRed=New-Object System.Drawing.Pen([System.Drawing.Color]::FromArgb(255,255,54,42),10); "
            "$bWhite=New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(255,255,232,224)); "
            "$fHud=New-Object System.Drawing.Font('Consolas',20,[System.Drawing.FontStyle]::Bold); "
            "$fWarn=New-Object System.Drawing.Font('Consolas',48,[System.Drawing.FontStyle]::Bold); "
            "$fCn=New-Object System.Drawing.Font('Microsoft YaHei',42,[System.Drawing.FontStyle]::Bold); "
            "$sfR=New-Object System.Drawing.StringFormat; $sfR.Alignment='Far'; "
            "$g.DrawString('BIO-RADAR MK.IV // CONTAIN-03',$fHud,$bGreen,28,22); "
            "$g.DrawString('DEPTH: -108.0m  SIG: 00%',$fHud,$bRed,(New-Object System.Drawing.RectangleF(540,22,456,40)),$sfR); "
            "$g.DrawString('SECTOR-0516 // 09-SHAFT',$fHud,$bGreen,28,718); "
            "$g.DrawString('CRIMSON_TILES: >300',$fHud,$bGreen,(New-Object System.Drawing.RectangleF(540,718,456,40)),$sfR); "
            "$g.FillRectangle($bDarkRed,92,266,840,244); $g.DrawRectangle($pRed,92,266,840,244); "
            "$sf=New-Object System.Drawing.StringFormat; $sf.Alignment='Center'; $sf.LineAlignment='Center'; "
            "$g.DrawString('[!] TARGET LOST',$fWarn,$bRed,(New-Object System.Drawing.RectangleF(92,280,840,96)),$sf); "
            "$g.DrawString('信号清零 · 生物特征消失',$fCn,$bWhite,(New-Object System.Drawing.RectangleF(92,384,840,108)),$sf); "
            f"$bmp.Save('{radar_p}',[System.Drawing.Imaging.ImageFormat]::Png); $g.Dispose(); $bmp.Dispose()"
        )
        subprocess.run(["powershell", "-NoProfile", "-Command", ps], check=False)
    return stencil_p, radar_p


def add_box(col, name, size, loc=(0, 0, 0), rot=(0, 0, 0), mat=None, parent=None, bevel=0.0):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0))
    o = bpy.context.active_object
    o.name = name
    o.scale = size
    bpy.ops.object.transform_apply(scale=True)
    if bevel > 0.0:
        bm = bmesh.new()
        bm.from_mesh(o.data)
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel, segments=2, affect='EDGES', clamp_overlap=True)
        bm.to_mesh(o.data)
        bm.free()
    for p in o.data.polygons:
        p.use_smooth = (bevel > 0.0)
    if mat:
        o.data.materials.append(mat)
    link_exclusive(o, col)
    if parent:
        o.parent = parent
    o.location = loc
    o.rotation_euler = rot
    return o


def add_cyl(col, name, r, depth, verts=20, loc=(0, 0, 0), rot=(0, 0, 0), mat=None, parent=None):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=r, depth=depth, location=(0, 0, 0))
    o = bpy.context.active_object
    o.name = name
    for p in o.data.polygons:
        p.use_smooth = True
    if mat:
        o.data.materials.append(mat)
    link_exclusive(o, col)
    if parent:
        o.parent = parent
    o.location = loc
    o.rotation_euler = rot
    return o


# ==============================================================================
# 1. HIGH-DETAIL EP03 HERO PROPS (REUSABLE ACROSS CHARACTER & ENVIRONMENTS)
# ==============================================================================

def build_double_flare_gun(col, name="Prop_DoubleFlareGun", parent=None, loc=(0, 0, 0), rot=(0, 0, 0)):
    """1998 Double-Barrel Orange-Red Industrial Emergency Flare Gun (oriented +Y barrel, +Z up)."""
    root = bpy.data.objects.new(name, None)
    root.empty_display_size = 0.06
    col.objects.link(root)
    if parent:
        root.parent = parent
    root.location = loc
    root.rotation_euler = rot

    mat_orange = make_pbr_mat("FlareGun_OrangePaint_Mat", "#D93B14", roughness=0.38, metallic=0.18, bump_scale=45, bump_strength=0.06, coat=0.25)
    mat_steel = make_pbr_mat("FlareGun_DarkSteel_Mat", "#2A2D32", roughness=0.36, metallic=0.88, bump_scale=60, bump_strength=0.05)
    mat_grip = make_pbr_mat("FlareGun_RubberGrip_Mat", "#181A1D", roughness=0.78, metallic=0.0, bump_scale=95, bump_strength=0.22)
    mat_brass = make_pbr_mat("FlareGun_BrassShell_Mat", "#C89B3C", roughness=0.32, metallic=0.92, bump_scale=40, bump_strength=0.03)

    # Twin side-by-side heavy break-action flare barrels (+Y forward)
    for sx in (-0.017, 0.017):
        add_cyl(col, f"{name}_Barrel_{sx:+.3f}", 0.0155, 0.19, 20, loc=(sx, 0.095, 0.025), rot=(math.radians(90), 0, 0), mat=mat_orange, parent=root)
        add_cyl(col, f"{name}_Bore_{sx:+.3f}", 0.0115, 0.012, 16, loc=(sx, 0.188, 0.025), rot=(math.radians(90), 0, 0), mat=mat_steel, parent=root)
        # Rear brass rim visible at breech
        add_cyl(col, f"{name}_ShellRim_{sx:+.3f}", 0.014, 0.012, 16, loc=(sx, 0.002, 0.025), rot=(math.radians(90), 0, 0), mat=mat_brass, parent=root)
    # Top sighting rib + front bead + barrel hinge lug
    add_box(col, f"{name}_TopRib", (0.012, 0.18, 0.010), loc=(0, 0.092, 0.042), mat=mat_steel, parent=root, bevel=0.002)
    add_box(col, f"{name}_UnderLug", (0.040, 0.09, 0.026), loc=(0, 0.048, 0.002), mat=mat_orange, parent=root, bevel=0.003)
    # Receiver frame + twin exposed hammers
    add_box(col, f"{name}_Receiver", (0.046, 0.072, 0.056), loc=(0, -0.026, 0.014), mat=mat_steel, parent=root, bevel=0.004)
    for sx in (-0.013, 0.013):
        add_box(col, f"{name}_Hammer_{sx:+.3f}", (0.009, 0.026, 0.024), loc=(sx, -0.056, 0.042), rot=(math.radians(-26), 0, 0), mat=mat_steel, parent=root, bevel=0.002)
    # Ergonomic angled rubber pistol grip + trigger guard + trigger
    add_box(col, f"{name}_Grip", (0.036, 0.044, 0.105), loc=(0, -0.044, -0.055), rot=(math.radians(20), 0, 0), mat=mat_grip, parent=root, bevel=0.006)
    add_box(col, f"{name}_TriggerGuard", (0.014, 0.056, 0.034), loc=(0, 0.006, -0.030), mat=mat_steel, parent=root, bevel=0.003)
    add_box(col, f"{name}_Trigger", (0.007, 0.012, 0.024), loc=(0, 0.004, -0.024), rot=(math.radians(-18), 0, 0), mat=mat_steel, parent=root, bevel=0.001)
    return root


def build_frag_grenade(col, name="Prop_FragGrenade", parent=None, loc=(0, 0, 0), rot=(0, 0, 0)):
    """1998 Military Defensive Frag Grenade (segmented cast-iron body, brass fuse, spoon lever, pull ring)."""
    root = bpy.data.objects.new(name, None)
    root.empty_display_size = 0.04
    col.objects.link(root)
    if parent:
        root.parent = parent
    root.location = loc
    root.rotation_euler = rot

    mat_body = make_pbr_mat("Grenade_OliveCastIron_Mat", "#36402B", roughness=0.58, metallic=0.62, bump_scale=85, bump_strength=0.18)
    mat_fuse = make_pbr_mat("Grenade_BrassAlloy_Mat", "#B08D42", roughness=0.34, metallic=0.90, bump_scale=50, bump_strength=0.05)
    mat_spoon = make_pbr_mat("Grenade_DarkSteel_Mat", "#2C3034", roughness=0.42, metallic=0.85, bump_scale=60, bump_strength=0.06)
    mat_band = make_pbr_mat("Grenade_YellowBand_Mat", "#D8A61E", roughness=0.45, metallic=0.10, bump_scale=40, bump_strength=0.04)

    # Segmented pineapple frag body (custom bmesh grid with raised fragmentation squares!)
    bm = bmesh.new()
    n_u, n_v = 32, 20
    v_top = bm.verts.new((0, 0, 0.046))
    v_bot = bm.verts.new((0, 0, -0.046))
    rings = []
    for iv in range(1, n_v):
        th = (iv / n_v) * math.pi
        st, ct = math.sin(th), math.cos(th)
        row_groove = abs(math.sin(th * 6.0)) ** 0.35
        ring = []
        for iu in range(n_u):
            ph = (iu / n_u) * math.tau
            col_groove = abs(math.sin(ph * 5.0)) ** 0.35
            seg = 0.94 + 0.085 * (row_groove * col_groove)
            rx = 0.0315 * seg * st
            rz = 0.045 * ct
            ring.append(bm.verts.new((math.cos(ph) * rx, math.sin(ph) * rx, rz)))
        rings.append(ring)
    for iu in range(n_u):
        iu2 = (iu + 1) % n_u
        bm.faces.new((v_top, rings[0][iu], rings[0][iu2])).smooth = True
        bm.faces.new((v_bot, rings[-1][iu2], rings[-1][iu])).smooth = True
    for iv in range(len(rings) - 1):
        for iu in range(n_u):
            iu2 = (iu + 1) % n_u
            bm.faces.new((rings[iv][iu], rings[iv + 1][iu], rings[iv + 1][iu2], rings[iv][iu2])).smooth = True
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(f"{name}_BodyMesh")
    bm.to_mesh(me); bm.free()
    me.materials.append(mat_body)
    body = bpy.data.objects.new(f"{name}_Body", me)
    col.objects.link(body); body.parent = root

    # Yellow explosive ID collar + hex fuse neck + top striker head
    add_cyl(col, f"{name}_YellowCollar", 0.0155, 0.009, 16, loc=(0, 0, 0.045), mat=mat_band, parent=root)
    add_cyl(col, f"{name}_FuseNeck", 0.0125, 0.022, 6, loc=(0, 0, 0.056), mat=mat_fuse, parent=root)
    add_box(col, f"{name}_FuseHead", (0.022, 0.030, 0.016), loc=(0, 0.004, 0.070), mat=mat_fuse, parent=root, bevel=0.002)
    # Curved safety lever spoon running down the +Y side
    add_box(col, f"{name}_SpoonTop", (0.014, 0.034, 0.005), loc=(0, 0.016, 0.076), rot=(math.radians(-16), 0, 0), mat=mat_spoon, parent=root, bevel=0.001)
    add_box(col, f"{name}_SpoonArm", (0.013, 0.005, 0.068), loc=(0, 0.036, 0.042), rot=(math.radians(9), 0, 0), mat=mat_spoon, parent=root, bevel=0.001)
    # Metallic pull-ring (torus on -X side)
    bpy.ops.mesh.primitive_torus_add(major_radius=0.013, minor_radius=0.0018, major_segments=20, minor_segments=8, location=(0, 0, 0))
    ring_o = bpy.context.active_object
    ring_o.name = f"{name}_PullRing"
    ring_o.data.materials.append(mat_spoon)
    link_exclusive(ring_o, col)
    ring_o.parent = root
    ring_o.location = (-0.021, 0.0, 0.068)
    ring_o.rotation_euler = (math.radians(90), math.radians(18), 0)
    return root


def build_burning_flare(col, name="Prop_BurningFlare", parent=None, loc=(0, 0, 0)):
    """Active blazing magnesium flare projectile + glowing ember tip + orange-red point light."""
    root = bpy.data.objects.new(name, None)
    col.objects.link(root)
    if parent:
        root.parent = parent
    root.location = loc
    mat_tube = make_pbr_mat("Flare_RedPaper_Mat", "#9E1B16", roughness=0.62, bump_scale=50, bump_strength=0.10)
    mat_glow = make_pbr_mat("Flare_MagCore_Mat", "#FFF0CC", roughness=0.15, emission_hex="#FF5A1A", emission_strength=28.0)
    add_cyl(col, f"{name}_Casing", 0.011, 0.095, 16, loc=(0, 0, 0), rot=(math.radians(90), 0, 0), mat=mat_tube, parent=root)
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=0.024, location=(0, 0, 0))
    tip = bpy.context.active_object; tip.name = f"{name}_MagFlame"
    tip.data.materials.append(mat_glow)
    link_exclusive(tip, col); tip.parent = root; tip.location = (0, 0.052, 0)
    ld = bpy.data.lights.new(f"{name}_Light", type='POINT')
    ld.energy = 85.0; ld.color = (1.0, 0.34, 0.08); ld.shadow_soft_size = 0.06
    lo = bpy.data.objects.new(f"{name}_Light", ld)
    col.objects.link(lo); lo.parent = root; lo.location = (0, 0.065, 0)
    return root


def _make_crimson_heart_mat(name="CrimsonHeart_Organ_Mat", glow_str=1.25):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name)
    nt = mat.node_tree
    bsdf = get_bsdf(nt)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    n1 = nt.nodes.new("ShaderNodeTexNoise")
    n1.inputs["Scale"].default_value = 5.8; n1.inputs["Detail"].default_value = 8.0; n1.inputs["Roughness"].default_value = 0.62; n1.inputs["Distortion"].default_value = 2.2
    nt.links.new(tc.outputs["Object"], n1.inputs["Vector"])
    cr = nt.nodes.new("ShaderNodeValToRGB")
    cr.color_ramp.elements[0].position = 0.20; cr.color_ramp.elements[0].color = hex_rgba("#160204")
    e1 = cr.color_ramp.elements.new(0.56); e1.color = hex_rgba("#5C080E")
    cr.color_ramp.elements[2].position = 0.88; cr.color_ramp.elements[2].color = hex_rgba("#9E1618")
    nt.links.new(n1.outputs["Fac"], cr.inputs["Fac"])
    nt.links.new(cr.outputs["Color"], bsdf.inputs["Base Color"])
    rm = nt.nodes.new("ShaderNodeMapRange"); rm.clamp = True
    rm.inputs["From Min"].default_value = 0.25; rm.inputs["From Max"].default_value = 0.80
    rm.inputs["To Min"].default_value = 0.16; rm.inputs["To Max"].default_value = 0.34
    nt.links.new(n1.outputs["Fac"], rm.inputs["Value"])
    nt.links.new(rm.outputs["Result"], bsdf.inputs["Roughness"])
    bsdf.inputs["Specular IOR Level"].default_value = 0.48
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.78
        bsdf.inputs["Coat Roughness"].default_value = 0.12
    if "Subsurface Weight" in bsdf.inputs:
        bsdf.inputs["Subsurface Weight"].default_value = 0.38
        bsdf.inputs["Subsurface Scale"].default_value = 0.045
        bsdf.inputs["Subsurface Radius"].default_value = (0.95, 0.12, 0.06)
    # Deep vein-localized crimson-amber bioluminescence (zero neon orange wash!)
    cr_e = nt.nodes.new("ShaderNodeValToRGB")
    cr_e.color_ramp.elements[0].position = 0.52; cr_e.color_ramp.elements[0].color = hex_rgba("#0E0102")
    e_em = cr_e.color_ramp.elements.new(0.76); e_em.color = hex_rgba("#A8170C")
    cr_e.color_ramp.elements[2].position = 0.94; cr_e.color_ramp.elements[2].color = hex_rgba("#E83814")
    nt.links.new(n1.outputs["Fac"], cr_e.inputs["Fac"])
    nt.links.new(cr_e.outputs["Color"], bsdf.inputs["Emission Color"])
    val_g = nt.nodes.new("ShaderNodeValue")
    val_g.name = "Heart_Glow"; val_g.label = "Heart_Glow"; val_g.outputs[0].default_value = glow_str
    nt.links.new(val_g.outputs[0], bsdf.inputs["Emission Strength"])
    bp = nt.nodes.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.52; bp.inputs["Distance"].default_value = 0.015
    nt.links.new(n1.outputs["Fac"], bp.inputs["Height"])
    nt.links.new(bp.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def _make_ruptured_core_mat(name="CrimsonHeart_RuptureCore_Mat"):
    """Wet clotted dark-crimson ruptured inner heart core with deep arterial ember glow (zero blown-out white!)."""
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name)
    nt = mat.node_tree
    bsdf = get_bsdf(nt)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    n1 = nt.nodes.new("ShaderNodeTexNoise")
    n1.inputs["Scale"].default_value = 8.5; n1.inputs["Detail"].default_value = 7.0
    n1.inputs["Roughness"].default_value = 0.60; n1.inputs["Distortion"].default_value = 2.8
    nt.links.new(tc.outputs["Object"], n1.inputs["Vector"])
    lw = nt.nodes.new("ShaderNodeLayerWeight"); lw.inputs["Blend"].default_value = 0.42
    # Deep clotted outer edges, arterial crimson interior
    cr = nt.nodes.new("ShaderNodeValToRGB")
    cr.color_ramp.elements[0].position = 0.22; cr.color_ramp.elements[0].color = hex_rgba("#1A0204")
    e1 = cr.color_ramp.elements.new(0.60); e1.color = hex_rgba("#6E0A10")
    cr.color_ramp.elements[2].position = 0.90; cr.color_ramp.elements[2].color = hex_rgba("#B81D12")
    nt.links.new(n1.outputs["Fac"], cr.inputs["Fac"])
    nt.links.new(cr.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.16
    bsdf.inputs["Specular IOR Level"].default_value = 0.52
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.92
        bsdf.inputs["Coat Roughness"].default_value = 0.08
    # Controlled deep ember glow inside crevices & facing center (never clips to flat white!)
    m_core = nt.nodes.new("ShaderNodeMath"); m_core.operation = 'MULTIPLY'
    inv_f = nt.nodes.new("ShaderNodeMath"); inv_f.operation = 'SUBTRACT'; inv_f.inputs[0].default_value = 1.0
    nt.links.new(lw.outputs["Facing"], inv_f.inputs[1])
    nt.links.new(n1.outputs["Fac"], m_core.inputs[0])
    nt.links.new(inv_f.outputs["Value"], m_core.inputs[1])
    cr_e = nt.nodes.new("ShaderNodeValToRGB")
    cr_e.color_ramp.elements[0].position = 0.18; cr_e.color_ramp.elements[0].color = hex_rgba("#1C0103")
    e_m = cr_e.color_ramp.elements.new(0.55); e_m.color = hex_rgba("#B8180C")
    cr_e.color_ramp.elements[2].position = 0.88; cr_e.color_ramp.elements[2].color = hex_rgba("#F23C14")
    nt.links.new(m_core.outputs["Value"], cr_e.inputs["Fac"])
    nt.links.new(cr_e.outputs["Color"], bsdf.inputs["Emission Color"])
    bsdf.inputs["Emission Strength"].default_value = 1.95
    bp = nt.nodes.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.58; bp.inputs["Distance"].default_value = 0.014
    nt.links.new(n1.outputs["Fac"], bp.inputs["Height"])
    nt.links.new(bp.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def _make_obsidian_crimson_tissue_mat(name="TissueSample_Bio_Mat", glow_str=0.48):
    """Wet obsidian-crimson biological mineral-flesh shader for Tissue Samples & Cavern Shards (zero Play-Doh orange!)."""
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name)
    nt = mat.node_tree
    bsdf = get_bsdf(nt)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    ao = nt.nodes.new("ShaderNodeAmbientOcclusion"); ao.samples = 8; ao.inputs["Distance"].default_value = 0.14
    n1 = nt.nodes.new("ShaderNodeTexNoise")
    n1.inputs["Scale"].default_value = 9.5; n1.inputs["Detail"].default_value = 8.0
    n1.inputs["Roughness"].default_value = 0.62; n1.inputs["Distortion"].default_value = 2.6
    nt.links.new(tc.outputs["Object"], n1.inputs["Vector"])
    n_vein = nt.nodes.new("ShaderNodeTexVoronoi"); n_vein.feature = 'DISTANCE_TO_EDGE'
    n_vein.inputs["Scale"].default_value = 10.5
    nt.links.new(tc.outputs["Object"], n_vein.inputs["Vector"])

    # Multiply noise by AO so undersides & folds sink into deep clotted obsidian-crimson
    m_ao = nt.nodes.new("ShaderNodeMath"); m_ao.operation = 'MULTIPLY'
    nt.links.new(n1.outputs["Fac"], m_ao.inputs[0]); nt.links.new(ao.outputs["AO"], m_ao.inputs[1])
    cr = nt.nodes.new("ShaderNodeValToRGB")
    cr.color_ramp.elements[0].position = 0.14; cr.color_ramp.elements[0].color = hex_rgba("#0E0103")
    e1 = cr.color_ramp.elements.new(0.52); e1.color = hex_rgba("#380409")
    cr.color_ramp.elements[2].position = 0.88; cr.color_ramp.elements[2].color = hex_rgba("#6E0B12")
    nt.links.new(m_ao.outputs["Value"], cr.inputs["Fac"])
    nt.links.new(cr.outputs["Color"], bsdf.inputs["Base Color"])

    rm = nt.nodes.new("ShaderNodeMapRange"); rm.clamp = True
    rm.inputs["From Min"].default_value = 0.25; rm.inputs["From Max"].default_value = 0.80
    rm.inputs["To Min"].default_value = 0.12; rm.inputs["To Max"].default_value = 0.28
    nt.links.new(n1.outputs["Fac"], rm.inputs["Value"])
    nt.links.new(rm.outputs["Result"], bsdf.inputs["Roughness"])
    bsdf.inputs["Specular IOR Level"].default_value = 0.55
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.92
        bsdf.inputs["Coat Roughness"].default_value = 0.08
    if "Subsurface Weight" in bsdf.inputs:
        bsdf.inputs["Subsurface Weight"].default_value = 0.26
        bsdf.inputs["Subsurface Scale"].default_value = 0.025
        bsdf.inputs["Subsurface Radius"].default_value = (0.85, 0.08, 0.05)

    # Fine thin glowing crimson arterial cracks ONLY (keeps surface menacingly dark & wet!)
    cr_v = nt.nodes.new("ShaderNodeValToRGB")
    cr_v.color_ramp.elements[0].position = 0.00; cr_v.color_ramp.elements[0].color = hex_rgba("#D42610")
    e_v = cr_v.color_ramp.elements.new(0.08); e_v.color = hex_rgba("#4A0406")
    cr_v.color_ramp.elements[2].position = 0.22; cr_v.color_ramp.elements[2].color = hex_rgba("#000000")
    nt.links.new(n_vein.outputs["Distance"], cr_v.inputs["Fac"])
    nt.links.new(cr_v.outputs["Color"], bsdf.inputs["Emission Color"])
    val_g = nt.nodes.new("ShaderNodeValue")
    val_g.name = "Tissue_Glow"; val_g.label = "Tissue_Glow"; val_g.outputs[0].default_value = glow_str
    nt.links.new(val_g.outputs[0], bsdf.inputs["Emission Strength"])

    bp = nt.nodes.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.52; bp.inputs["Distance"].default_value = 0.012
    nt.links.new(n1.outputs["Fac"], bp.inputs["Height"])
    nt.links.new(bp.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def build_crimson_heart_intact(col, name="Prop_CrimsonHeart_Intact", parent=None, loc=(0, 0, 0), scale=1.0):
    """Organic pulsating Terraria Crimson Heart (~0.95m tall) with raised branching vessels & amber-crimson core glow."""
    mat_h = _make_crimson_heart_mat("CrimsonHeart_Organ_Mat", glow_str=1.55)
    bm = bmesh.new()
    res_u, res_v = 48, 36
    def hpos(th, ph):
        st, ct = math.sin(th), math.cos(th)
        cp, sp = math.cos(ph), math.sin(ph)
        # Bilateral heart-lobe silhouette matching `Crimson_Heart_zoom.png`!
        lobe_top = 1.0 + 0.24 * math.exp(-((abs(cp) - 0.58) / 0.36) ** 2) * max(0.0, ct) ** 0.7
        cleft = -0.18 * math.exp(-(cp / 0.20) ** 2) * max(0.0, ct) ** 1.4
        taper = 1.0 - 0.54 * (max(0.0, -ct) ** 1.35)
        vein = 0.055 * math.exp(-((math.sin(ph * 4.0 + ct * 3.8)) / 0.18) ** 2)
        rr = (lobe_top + cleft + vein) * taper
        return Vector((cp * st * 0.44 * rr, sp * st * 0.36 * rr, ct * 0.50 * (1.0 + 0.08 * lobe_top + cleft)))

    vn = bm.verts.new(hpos(0, 0)); vs = bm.verts.new(hpos(math.pi, 0))
    rings = [[bm.verts.new(hpos((iv / res_v) * math.pi, (iu / res_u) * math.tau)) for iu in range(res_u)] for iv in range(1, res_v)]
    for iu in range(res_u):
        iu2 = (iu + 1) % res_u
        bm.faces.new((vn, rings[0][iu], rings[0][iu2])).smooth = True
        bm.faces.new((vs, rings[-1][iu2], rings[-1][iu])).smooth = True
    for iv in range(len(rings) - 1):
        for iu in range(res_u):
            iu2 = (iu + 1) % res_u
            bm.faces.new((rings[iv][iu], rings[iv + 1][iu], rings[iv + 1][iu2], rings[iv][iu2])).smooth = True
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(f"{name}_Mesh")
    bm.to_mesh(me); bm.free()
    me.materials.append(mat_h)
    obj = bpy.data.objects.new(name, me)
    col.objects.link(obj)
    if parent:
        obj.parent = parent
    obj.location = loc
    obj.scale = (scale, scale, scale)
    return obj


def build_crimson_heart_shattered(col, name="Prop_CrimsonHeart_Shattered", parent=None, loc=(0, 0, 0), scale=1.0):
    """Freshly ruptured 3rd Crimson Heart cavity shell oozing glowing amber-crimson spore core (S01 focal piece!)."""
    root = bpy.data.objects.new(name, None)
    col.objects.link(root)
    if parent:
        root.parent = parent
    root.location = loc
    root.scale = (scale, scale, scale)

    mat_shell = _make_crimson_heart_mat("CrimsonHeart_Shell_Mat", glow_str=0.55)
    mat_core = _make_ruptured_core_mat("CrimsonHeart_RuptureCore_Mat")
    mat_tend = _make_obsidian_crimson_tissue_mat("CrimsonHeart_Tendril_Mat", glow_str=0.35)

    # Torn jagged thick fleshy cavity shell + organic wall-blending outer collar
    bm = bmesh.new()
    res_u, res_v = 48, 24
    rings = []
    for iv in range(res_v + 1):
        tv = iv / res_v
        ring = []
        for iu in range(res_u):
            ph = (iu / res_u) * math.tau
            cp, sp = math.cos(ph), math.sin(ph)
            jag = 0.18 * math.sin(ph * 5.0 + 0.5) + 0.11 * math.cos(ph * 8.0 - 0.8) + 0.06 * math.sin(ph * 13.0)
            th = tv * (1.68 + jag)
            flare = 1.0 + 0.30 * (tv ** 2.4) * (0.65 + 0.35 * math.sin(ph * 5.0))
            wrinkle = 1.0 + 0.06 * math.sin(ph * 9.0 + tv * 6.0)
            x = cp * math.sin(th) * 0.44 * flare * wrinkle
            y = math.cos(th) * 0.40 + 0.12
            z = sp * math.sin(th) * 0.48 * flare * wrinkle
            ring.append(bm.verts.new((x, y, z)))
        rings.append(ring)
    for iv in range(res_v):
        for iu in range(res_u):
            iu2 = (iu + 1) % res_u
            bm.faces.new((rings[iv][iu], rings[iv][iu2], rings[iv + 1][iu2], rings[iv + 1][iu])).smooth = True
    bmesh.ops.solidify(bm, geom=list(bm.faces), thickness=0.075)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(f"{name}_ShellMesh")
    bm.to_mesh(me); bm.free()
    me.materials.append(mat_shell)
    sh = bpy.data.objects.new(f"{name}_Shell", me)
    col.objects.link(sh); sh.parent = root

    # Exposed high-res organic ruptured wet arterial core (dark-crimson ember veins, ZERO blown-out white polygon!)
    bm_c = bmesh.new()
    bmesh.ops.create_icosphere(bm_c, subdivisions=4, radius=0.20)
    for v in bm_c.verts:
        p = v.co
        d = (1.0
             + 0.22 * math.sin(p.x * 20.0 + 0.4) * math.cos(p.z * 18.0 - 0.3)
             + 0.14 * math.sin(p.y * 28.0 + p.x * 14.0)
             + 0.08 * math.cos(p.z * 36.0 - p.y * 22.0))
        v.co.x *= 1.12 * d; v.co.y *= 0.88 * d; v.co.z *= 1.22 * d
    bmesh.ops.recalc_face_normals(bm_c, faces=bm_c.faces)
    me_c = bpy.data.meshes.new(f"{name}_CoreMesh")
    bm_c.to_mesh(me_c); bm_c.free()
    for p in me_c.polygons:
        p.use_smooth = True
    me_c.materials.append(mat_core)
    core = bpy.data.objects.new(f"{name}_GlowingCore", me_c)
    col.objects.link(core); core.parent = root; core.location = (0, 0.10, -0.02)

    # 5 wet torn arterial tendrils bridging ruptured core to cavity shell rim
    for ti in range(5):
        ang = (ti / 5.0) * math.tau + 0.35
        cd = bpy.data.curves.new(f"{name}_Tendril_{ti}", 'CURVE')
        cd.dimensions = '3D'; cd.bevel_depth = 0.016; cd.bevel_resolution = 4
        sp_c = cd.splines.new('BEZIER'); sp_c.bezier_points.add(2)
        pts_t = [
            Vector((math.cos(ang) * 0.14, 0.08, math.sin(ang) * 0.15)),
            Vector((math.cos(ang + 0.18) * 0.30, -0.02, math.sin(ang + 0.18) * 0.32)),
            Vector((math.cos(ang) * 0.44, 0.06, math.sin(ang) * 0.48)),
        ]
        for bp_i, pt in enumerate(pts_t):
            bp = sp_c.bezier_points[bp_i]
            bp.co = pt; bp.handle_left_type = 'AUTO'; bp.handle_right_type = 'AUTO'
            bp.radius = 1.15 - 0.25 * bp_i
        cd.materials.append(mat_tend)
        to = bpy.data.objects.new(f"{name}_Tendril_{ti}", cd)
        col.objects.link(to); to.parent = root

    ld = bpy.data.lights.new(f"{name}_SporeLight", type='POINT')
    ld.energy = 72.0; ld.color = (1.0, 0.15, 0.06); ld.shadow_soft_size = 0.32
    lo = bpy.data.objects.new(f"{name}_SporeLight", ld)
    col.objects.link(lo); lo.parent = root; lo.location = (0, -0.24, 0.0)
    return root


def build_crimson_shard(col, name="Prop_CrimsonShard", seed=1, parent=None, loc=(0, 0, 0), rot=(0, 0, 0), scale=1.0):
    """Wet dark obsidian-crimson ruptured heart fragment scattered along S01 sprint passage."""
    rng = random.Random(seed)
    mat_s = _make_obsidian_crimson_tissue_mat("CrimsonShard_Glow_Mat", glow_str=0.42)
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=3, radius=0.13)
    sx, sy, sz = rng.uniform(0.75, 1.45), rng.uniform(0.45, 0.92), rng.uniform(0.22, 0.48)
    ph1, ph2 = rng.uniform(0, 6.28), rng.uniform(0, 6.28)
    for v in bm.verts:
        p = v.co
        # Smooth organic mineral-flesh crags (no spiky bright orange low-poly rocks!)
        crag = (0.82
                + 0.22 * math.sin(p.x * 24.0 + ph1) * math.cos(p.y * 22.0 + ph2)
                + 0.14 * math.sin(p.z * 32.0 - ph1))
        v.co.x *= sx * crag; v.co.y *= sy * crag; v.co.z *= sz * crag
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(f"{name}_Mesh")
    bm.to_mesh(me); bm.free()
    for p in me.polygons:
        p.use_smooth = True
    me.materials.append(mat_s)
    obj = bpy.data.objects.new(name, me)
    col.objects.link(obj)
    if parent:
        obj.parent = parent
    obj.location = loc; obj.rotation_euler = rot; obj.scale = (scale, scale, scale)
    return obj


def build_tissue_sample(col, name="Prop_TissueSample", seed=10, parent=None, loc=(0, 0, 0), scale=1.0):
    """Terraria Tissue Sample — irregular wet obsidian-crimson multi-lobed biological nodule adhering to concrete."""
    rng = random.Random(seed)
    mat_t = _make_obsidian_crimson_tissue_mat("TissueSample_Bio_Mat", glow_str=0.52)
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=4, radius=0.112)
    # 4 random asymmetric lobe centers so silhouette is genuinely organic & non-boxy!
    lobes = [
        (Vector((rng.uniform(-0.07, 0.07), rng.uniform(-0.06, 0.06), rng.uniform(-0.02, 0.05))), rng.uniform(0.22, 0.42))
        for _ in range(4)
    ]
    ph_a, ph_b = rng.uniform(0, 6.28), rng.uniform(0, 6.28)
    for v in bm.verts:
        p = v.co.copy()
        ang = math.atan2(p.y, p.x)
        # Radial organic asymmetry (breaks square sin*cos symmetry!)
        rad_asym = 1.0 + 0.22 * math.sin(ang * 3.0 + ph_a) + 0.14 * math.cos(ang * 5.0 - ph_b)
        lobe_add = sum(amp * math.exp(-((p - lc).length / 0.075) ** 2) for lc, amp in lobes)
        wrinkle = 0.08 * math.sin(p.x * 46.0 + ph_a) * math.cos(p.y * 42.0 + ph_b) + 0.06 * math.sin(p.z * 54.0)
        sc_rad = rad_asym + lobe_add + wrinkle
        v.co.x *= 1.15 * sc_rad
        v.co.y *= 0.94 * sc_rad
        v.co.z *= 0.64 * (1.0 + 0.65 * lobe_add + wrinkle)
        # Softly flatten & flare wet base onto concrete ground so it looks heavy & adhered (not hovering block!)
        if v.co.z < -0.015:
            t_flat = min(1.0, (-0.015 - v.co.z) / 0.065)
            v.co.x *= (1.0 + 0.18 * t_flat)
            v.co.y *= (1.0 + 0.18 * t_flat)
            v.co.z = -0.015 - (-0.015 - v.co.z) * 0.22
    # Shift bottom to sit flush on Z = 0.0
    min_z = min(v.co.z for v in bm.verts)
    for v in bm.verts:
        v.co.z -= min_z
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(f"{name}_Mesh")
    bm.to_mesh(me); bm.free()
    for p in me.polygons:
        p.use_smooth = True
    me.materials.append(mat_t)
    obj = bpy.data.objects.new(name, me)
    col.objects.link(obj)
    if parent:
        obj.parent = parent
    obj.location = loc; obj.scale = (scale, scale, scale)
    return obj


def build_cracked_yellow_hardhat(col, name="Prop_Fallen_CrackedHardHat", parent=None, loc=(0, 0, 0), rot=(0, 0, 0), lamp_energy=185.0):
    """Lost miner's dirty cracked yellow hard hat with live cool-white Spot headlamp (S01 centerpiece!)."""
    root = bpy.data.objects.new(name, None)
    col.objects.link(root)
    if parent:
        root.parent = parent
    root.location = loc; root.rotation_euler = rot

    mat_hat = make_pbr_mat("FallenHat_DirtyYellow_Mat", "#B87A0A", roughness=0.46, bump_scale=42, bump_strength=0.14, coat=0.18)
    mat_dark = make_pbr_mat("FallenHat_DarkPlastic_Mat", "#15171A", roughness=0.62, bump_scale=60, bump_strength=0.08)
    mat_lens = make_pbr_mat("FallenHat_LensGlow_Mat", "#F2F8FF", roughness=0.10, emission_hex="#DCF0FF", emission_strength=18.0)

    bpy.ops.mesh.primitive_uv_sphere_add(segments=28, ring_count=16, radius=0.138, location=(0, 0, 0))
    dome = bpy.context.active_object; dome.name = f"{name}_Dome"
    bm = bmesh.new(); bm.from_mesh(dome.data)
    del_v = [v for v in bm.verts if v.co.z < -0.025]
    if del_v:
        bmesh.ops.delete(bm, geom=del_v, context='VERTS')
    for v in bm.verts:
        v.co.y *= 1.14
        v.co.z = (v.co.z + 0.025) * 0.96
    bmesh.ops.solidify(bm, geom=list(bm.faces), thickness=0.006)
    bm.to_mesh(dome.data); bm.free()
    for p in dome.data.polygons:
        p.use_smooth = True
    dome.data.materials.append(mat_hat)
    link_exclusive(dome, col); dome.parent = root

    add_box(col, f"{name}_Ridge", (0.044, 0.225, 0.036), loc=(0, 0, 0.132), mat=mat_hat, parent=root, bevel=0.008)
    brim = add_cyl(col, f"{name}_Brim", 0.146, 0.012, 28, loc=(0, 0.034, 0.008), mat=mat_hat, parent=root)
    brim.scale = (1.02, 1.24, 1.0)
    # Jagged impact crack across crown
    add_box(col, f"{name}_Crack1", (0.008, 0.145, 0.010), loc=(0.046, 0.02, 0.120), rot=(math.radians(-16), math.radians(24), math.radians(-18)), mat=mat_dark, parent=root)
    add_box(col, f"{name}_Crack2", (0.007, 0.075, 0.009), loc=(0.076, -0.02, 0.102), rot=(math.radians(14), math.radians(38), math.radians(28)), mat=mat_dark, parent=root)
    # Elastic strap + headlamp housing + glowing lens + real Spot light (+Y forward)
    add_cyl(col, f"{name}_LampHousing", 0.029, 0.042, 18, loc=(0, 0.156, 0.054), rot=(math.radians(90), 0, 0), mat=mat_dark, parent=root)
    add_cyl(col, f"{name}_LampLens", 0.023, 0.008, 18, loc=(0, 0.178, 0.054), rot=(math.radians(90), 0, 0), mat=mat_lens, parent=root)

    ld = bpy.data.lights.new(f"{name}_Headlamp_Spot", type='SPOT')
    ld.energy = lamp_energy; ld.color = (0.86, 0.94, 1.0)
    ld.spot_size = math.radians(58.0); ld.spot_blend = 0.42; ld.shadow_soft_size = 0.03
    lo = bpy.data.objects.new(f"{name}_Headlamp_Spot", ld)
    col.objects.link(lo); lo.parent = root
    lo.location = (0, 0.186, 0.054)
    lo.rotation_euler = (math.radians(90), 0, 0)
    return root


def build_sledgehammer(col, name="Prop_Sledgehammer", parent=None, loc=(0, 0, 0), rot=(0, 0, 0)):
    """Heavy mining sledgehammer stained with crimson dust (~0.88m handle)."""
    root = bpy.data.objects.new(name, None)
    col.objects.link(root)
    if parent:
        root.parent = parent
    root.location = loc; root.rotation_euler = rot
    mat_wood = make_pbr_mat("Hammer_HickoryWood_Mat", "#6A472B", roughness=0.72, bump_scale=35, bump_strength=0.18)
    mat_iron = make_pbr_mat("Hammer_CastIron_Mat", "#2C282B", roughness=0.46, metallic=0.86, bump_scale=70, bump_strength=0.14)
    h = add_cyl(col, f"{name}_Handle", 0.020, 0.86, 16, loc=(0, 0, 0), mat=mat_wood, parent=root)
    h.scale = (0.85, 1.18, 1.0)
    add_box(col, f"{name}_Head", (0.072, 0.195, 0.072), loc=(0, 0, 0.39), mat=mat_iron, parent=root, bevel=0.012)
    return root


def build_burnt_dynamite_stub(col, name="Prop_BurntDynamite_Stub", parent=None, loc=(0, 0, 0), rot=(0, 0, 0)):
    """Charred red-paper dynamite stub left from blasting Crimstone (bridges EP02 hard-rock rule!)."""
    root = bpy.data.objects.new(name, None)
    col.objects.link(root)
    if parent:
        root.parent = parent
    root.location = loc; root.rotation_euler = rot
    mat_red = make_pbr_mat("DynStub_RedPaper_Mat", "#8E1D18", roughness=0.68, bump_scale=45, bump_strength=0.12)
    mat_char = make_pbr_mat("DynStub_Charred_Mat", "#161414", roughness=0.88, bump_scale=90, bump_strength=0.25)
    for dx, dy in [(-0.016, 0), (0.016, 0), (0, 0.024)]:
        add_cyl(col, f"{name}_Stick_{dx:+.3f}_{dy:+.3f}", 0.015, 0.15, 16, loc=(dx, dy, 0), mat=mat_red, parent=root)
        add_cyl(col, f"{name}_Char_{dx:+.3f}_{dy:+.3f}", 0.0155, 0.026, 16, loc=(dx, dy, 0.072), mat=mat_char, parent=root)
    add_cyl(col, f"{name}_Band", 0.035, 0.018, 20, loc=(0, 0.008, -0.02), mat=mat_char, parent=root)
    return root


def build_undertaker_revolver(col, name="Prop_TheUndertaker_Revolver", parent=None, loc=(0, 0, 0), rot=(0, 0, 0)):
    """Terraria 1st Crimson Heart guaranteed drop easter egg: Antique crimson-blued revolver (The Undertaker)."""
    root = bpy.data.objects.new(name, None)
    col.objects.link(root)
    if parent:
        root.parent = parent
    root.location = loc; root.rotation_euler = rot

    mat_gun = make_pbr_mat("Undertaker_CrimsonSteel_Mat", "#4D1318", roughness=0.34, metallic=0.88, bump_scale=55, bump_strength=0.06, coat=0.20)
    mat_dark = make_pbr_mat("Undertaker_DarkIron_Mat", "#1C181A", roughness=0.40, metallic=0.90, bump_scale=70, bump_strength=0.08)
    mat_bone = make_pbr_mat("Undertaker_BoneGrip_Mat", "#C4B193", roughness=0.48, bump_scale=40, bump_strength=0.10)

    # Long octagonal barrel (+Y forward) + under-barrel ejector rod + front blade sight
    add_cyl(col, f"{name}_Barrel", 0.0115, 0.185, 8, loc=(0, 0.135, 0.024), rot=(math.radians(90), 0, 0), mat=mat_gun, parent=root)
    add_cyl(col, f"{name}_EjectorRod", 0.0055, 0.140, 12, loc=(0, 0.115, 0.008), rot=(math.radians(90), 0, 0), mat=mat_dark, parent=root)
    add_box(col, f"{name}_FrontSight", (0.004, 0.018, 0.014), loc=(0, 0.215, 0.036), mat=mat_dark, parent=root, bevel=0.001)
    # 6-shot fluted revolving cylinder
    add_cyl(col, f"{name}_Cylinder", 0.022, 0.052, 18, loc=(0, 0.014, 0.018), rot=(math.radians(90), 0, 0), mat=mat_dark, parent=root)
    # Top strap + frame + hammer + trigger guard
    add_box(col, f"{name}_FrameTop", (0.024, 0.072, 0.012), loc=(0, 0.012, 0.041), mat=mat_gun, parent=root, bevel=0.002)
    add_box(col, f"{name}_FrameRear", (0.026, 0.044, 0.058), loc=(0, -0.028, 0.014), mat=mat_gun, parent=root, bevel=0.004)
    add_box(col, f"{name}_Hammer", (0.008, 0.024, 0.022), loc=(0, -0.046, 0.044), rot=(math.radians(-30), 0, 0), mat=mat_dark, parent=root, bevel=0.002)
    add_box(col, f"{name}_TriggerGuard", (0.012, 0.052, 0.030), loc=(0, 0.002, -0.026), mat=mat_gun, parent=root, bevel=0.003)
    # Curved antique ivory-bone pistol grip
    add_box(col, f"{name}_BoneGrip", (0.028, 0.040, 0.100), loc=(0, -0.052, -0.052), rot=(math.radians(26), 0, 0), mat=mat_bone, parent=root, bevel=0.007)
    return root


def build_wall_bioradar_1998(col, name="Prop_WallBioRadar_1998", parent=None, loc=(0, 0, 0), rot=(0, 0, 0)):
    """1998 Wall-Mounted Bio-Radar Terminal with razor-sharp `[!] TARGET LOST` CRT screen & red alert strobe."""
    _, radar_tex = ensure_ui_textures()
    root = bpy.data.objects.new(name, None)
    col.objects.link(root)
    if parent:
        root.parent = parent
    root.location = loc; root.rotation_euler = rot

    mat_case = make_pbr_mat("BioRadar_MilGreen_Mat", "#2C3B2D", roughness=0.52, metallic=0.58, bump_scale=55, bump_strength=0.10)
    mat_bezel = make_pbr_mat("BioRadar_DarkRubber_Mat", "#141618", roughness=0.72, bump_scale=80, bump_strength=0.12)
    mat_btn = make_pbr_mat("BioRadar_AmberBtn_Mat", "#D48818", roughness=0.36, emission_hex="#FF981A", emission_strength=1.4)
    mat_led = make_pbr_mat("BioRadar_AlertLED_Mat", "#FF1E14", roughness=0.20, emission_hex="#FF2218", emission_strength=14.0)

    # CRT screen material with packed crisp 1024x768 `[!] TARGET LOST` texture
    mat_scr_name = "BioRadar_Screen_TargetLost_Mat"
    if mat_scr_name in bpy.data.materials:
        mat_scr = bpy.data.materials[mat_scr_name]
    else:
        mat_scr = bpy.data.materials.new(mat_scr_name)
        nt = mat_scr.node_tree
        bsdf = get_bsdf(nt)
        t_img = nt.nodes.new("ShaderNodeTexImage")
        t_img.image = bpy.data.images.load(radar_tex, check_existing=True)
        nt.links.new(t_img.outputs["Color"], bsdf.inputs["Base Color"])
        nt.links.new(t_img.outputs["Color"], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = 2.6
        bsdf.inputs["Roughness"].default_value = 0.16
        bsdf.inputs["Specular IOR Level"].default_value = 0.15  # Low glare so text stays 100% crisp!

    # Heavy steel wall housing (faces -Y)
    add_box(col, f"{name}_Case", (0.34, 0.14, 0.30), loc=(0, 0.07, 0), mat=mat_case, parent=root, bevel=0.010)
    add_box(col, f"{name}_Bezel", (0.30, 0.03, 0.23), loc=(0, 0.002, 0.018), mat=mat_bezel, parent=root, bevel=0.006)

    # UV-mapped CRT screen plane facing -Y
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    w, h = 0.132, 0.099
    v0 = bm.verts.new((-w, -0.014, 0.018 - h))
    v1 = bm.verts.new(( w, -0.014, 0.018 - h))
    v2 = bm.verts.new(( w, -0.014, 0.018 + h))
    v3 = bm.verts.new((-w, -0.014, 0.018 + h))
    f = bm.faces.new((v0, v1, v2, v3))
    for lp, coord in zip(f.loops, [(0, 0), (1, 0), (1, 1), (0, 1)]):
        lp[uv].uv = coord
    me_s = bpy.data.meshes.new(f"{name}_ScreenMesh")
    bm.to_mesh(me_s); bm.free()
    me_s.materials.append(mat_scr)
    scr = bpy.data.objects.new(f"{name}_Screen", me_s)
    col.objects.link(scr); scr.parent = root

    # Bottom control buttons + top flashing red alert beacon
    for i in range(4):
        add_box(col, f"{name}_Btn_{i}", (0.028, 0.018, 0.018), loc=(-0.10 + i * 0.048, -0.008, -0.116), mat=mat_btn if i == 3 else mat_bezel, parent=root, bevel=0.002)
    add_cyl(col, f"{name}_AlertLED", 0.014, 0.024, 16, loc=(0.125, -0.008, -0.116), rot=(math.radians(90), 0, 0), mat=mat_led, parent=root)
    return root


# ==============================================================================
# 2. LAO CHEN (异常封控 · 搜救队长) FULL RIG + HAZMAT SUIT + GEAR BUILDER
# ==============================================================================

def _make_hazmat_fabric_mat(name, base_hex="#BDC4CB", dark_hex="#7E868E", mud_hex="#3A2824", is_lower=False):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name)
    nt = mat.node_tree
    bsdf = get_bsdf(nt)
    tc = nt.nodes.new("ShaderNodeTexCoord")

    # Crinkled Tyvek lightweight protective suit folds & micro-weave
    n_fold = nt.nodes.new("ShaderNodeTexNoise")
    n_fold.inputs["Scale"].default_value = 9.5; n_fold.inputs["Detail"].default_value = 10.0; n_fold.inputs["Distortion"].default_value = 1.6
    nt.links.new(tc.outputs["Object"], n_fold.inputs["Vector"])

    n_weave = nt.nodes.new("ShaderNodeTexNoise")
    n_weave.inputs["Scale"].default_value = 85.0; n_weave.inputs["Detail"].default_value = 8.0
    nt.links.new(tc.outputs["Object"], n_weave.inputs["Vector"])

    cr = nt.nodes.new("ShaderNodeValToRGB")
    cr.color_ramp.elements[0].position = 0.25; cr.color_ramp.elements[0].color = hex_rgba(dark_hex)
    cr.color_ramp.elements[1].position = 0.72; cr.color_ramp.elements[1].color = hex_rgba(base_hex)
    nt.links.new(n_fold.outputs["Fac"], cr.inputs["Fac"])

    if is_lower:
        # Subtle lower-leg mud/crimson-dust weathering near boots (Mixamo Y-up: local Y < 55cm!)
        sep = nt.nodes.new("ShaderNodeSeparateXYZ")
        nt.links.new(tc.outputs["Object"], sep.inputs["Vector"])
        m_mud = nt.nodes.new("ShaderNodeMapRange"); m_mud.clamp = True
        m_mud.inputs["From Min"].default_value = 55.0; m_mud.inputs["From Max"].default_value = 8.0
        nt.links.new(sep.outputs["Y"], m_mud.inputs["Value"])
        mix_c = nt.nodes.new("ShaderNodeMix"); mix_c.data_type = 'RGBA'
        nt.links.new(m_mud.outputs["Result"], mix_c.inputs[0])
        nt.links.new(cr.outputs["Color"], mix_c.inputs[6])
        mix_c.inputs[7].default_value = hex_rgba(mud_hex)
        nt.links.new(mix_c.outputs[2], bsdf.inputs["Base Color"])
    else:
        nt.links.new(cr.outputs["Color"], bsdf.inputs["Base Color"])

    bsdf.inputs["Roughness"].default_value = 0.56
    bsdf.inputs["Specular IOR Level"].default_value = 0.36
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.14  # Slight damp protective Tyvek sheen!
        bsdf.inputs["Coat Roughness"].default_value = 0.32

    b1 = nt.nodes.new("ShaderNodeBump"); b1.inputs["Strength"].default_value = 0.32; b1.inputs["Distance"].default_value = 0.012
    nt.links.new(n_fold.outputs["Fac"], b1.inputs["Height"])
    b2 = nt.nodes.new("ShaderNodeBump"); b2.inputs["Strength"].default_value = 0.14; b2.inputs["Distance"].default_value = 0.003
    nt.links.new(n_weave.outputs["Fac"], b2.inputs["Height"])
    nt.links.new(b1.outputs["Normal"], b2.inputs["Normal"])
    nt.links.new(b2.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def _attach_world_obj_to_bone(obj, arm_obj, bone_name):
    """Parent a world-positioned object cleanly to a Mixamo bone in rest pose without jumping."""
    bpy.context.view_layer.update()
    mw = obj.matrix_world.copy()
    obj.parent = arm_obj
    obj.parent_type = 'BONE'
    obj.parent_bone = bone_name
    pb = arm_obj.pose.bones[bone_name]
    bone_tail_world = arm_obj.matrix_world @ Matrix.Translation(pb.tail) @ pb.matrix.to_3x3().to_4x4()
    obj.matrix_parent_inverse = bone_tail_world.inverted()
    obj.matrix_world = mw


def build_laochen_rig_in_scene(col, location=(0, 0, 0), rotation=(0, 0, 0), equip_in_hand=None):
    """
    Build complete Lao Chen (异常封控 · 搜救队长) 1.75m Mixamo-rigged character in `col`:
      - Imports 13,699-vert realistic human base + 65-bone Mixamo armature from EP02 shot06
      - Transforms suit to crinkled light silver-grey Tyvek hazmat coverall (ZERO Lao Zhou clone!)
      - Adds sculpted draped hazmat hood + white dual-lamp containment helmet + real Spot headlamp
      - Adds crisp curved `异常封控` back stencil patch (unobstructed on upper back!)
      - Adds charcoal reflective emergency chest rig + radio handset + holstered double-barrel flare gun + 2 frag grenades
      - Adds torn left shoulder-sleeve alien ichor patch (keyframeable `Ichor_Glow`)
      - Adds RightHand weapon sockets (`LaoChen_Hand_FlareGun`, `LaoChen_Hand_Grenade`) for actions!
    """
    stencil_tex, _ = ensure_ui_textures()

    with bpy.data.libraries.load(EP02_SHOT06_BLEND, link=False) as (df, dt):
        dt.objects = ["LaoZhou_Armature", "LaoZhou_Body"]

    arm = None; body = None
    for o in dt.objects:
        if o is None:
            continue
        col.objects.link(o)
        if o.type == 'ARMATURE':
            arm = o
        elif o.type == 'MESH':
            body = o

    if arm is None or body is None:
        raise RuntimeError(f"Failed to append LaoZhou_Armature/Body from {EP02_SHOT06_BLEND}")

    arm.name = "LaoChen_Armature"
    arm.data.name = "LaoChen_ArmatureData"
    body.name = "LaoChen_Body"
    body.data.name = "LaoChen_BodyMesh"
    # CRITICAL: Wipe BOTH active action AND inherited EP02 NLA tracks so rest pose is 100% clean!
    if arm.animation_data:
        arm.animation_data_clear()
    if body.animation_data:
        body.animation_data_clear()
    for pb in arm.pose.bones:
        pb.matrix_basis.identity()

    # Stand cleanly upright facing -Y at origin (0,0,0), exact height ~1.75m!
    arm.location = (0.0, 0.0, 0.0)
    arm.rotation_euler = (math.radians(90.0), 0.0, 0.0)
    arm.scale = (0.0099, 0.0099, 0.0099)
    bpy.context.view_layer.update()

    # Replace ALL 5 body material slots with clean silver-grey lightweight hazmat containment look!
    mat_upper = _make_hazmat_fabric_mat("LaoChen_HazmatUpper_Mat", "#C4CBD2", "#8E969F", is_lower=False)
    mat_lower = _make_hazmat_fabric_mat("LaoChen_HazmatLower_Mat", "#B6BEC6", "#7E868F", "#382522", is_lower=True)
    mat_mask = make_pbr_mat("LaoChen_GasMaskRubber_Mat", "#181B1F", roughness=0.52, metallic=0.12, bump_scale=65, bump_strength=0.10)
    mat_gloves = make_pbr_mat("LaoChen_NitrileGloves_Mat", "#262B32", roughness=0.44, bump_scale=85, bump_strength=0.08, coat=0.18)

    for i, m in enumerate(body.data.materials):
        if m is None:
            continue
        mn = m.name
        if "CoverallUpper" in mn or "HiVis" in mn:
            body.data.materials[i] = mat_upper  # Unify torso/vest into clean unobstructed silver-grey hazmat!
        elif "PantsBoots" in mn:
            body.data.materials[i] = mat_lower
        elif "WorkGloves" in mn:
            body.data.materials[i] = mat_gloves
        else:
            body.data.materials[i] = mat_mask

    # World-space bone anchor helper
    def b_world(bname, t=0.5):
        b = arm.data.bones[bname]
        return arm.matrix_world @ b.head_local.lerp(b.tail_local, t)

    p_head = b_world("mixamorig:Head", 0.45)
    p_spine2 = b_world("mixamorig:Spine2", 0.48)
    p_larm = b_world("mixamorig:LeftArm", 0.45)
    p_rhand = b_world("mixamorig:RightHand", 0.55)

    # 1. Sculpted Draped Hazmat Hood + Storm Collar (wraps back/sides/neck cleanly, leaving gas mask face 100% open!)
    bm_h = bmesh.new()
    res_u, res_v = 36, 20
    rings = []
    for iv in range(res_v + 1):
        tv = iv / res_v
        ring = []
        for iu in range(res_u):
            # Sweep only across back/sides (phi from -130° to +130° around +Y back!) -> wide open face window (-Y)!
            ang = lerp(math.radians(-125.0), math.radians(125.0), iu / res_u)
            sx_a = math.sin(ang)
            sy_a = math.cos(ang)  # +1 = back (+Y), negative = cheek/jaw rim
            th = lerp(math.radians(8.0), math.radians(162.0), tv)
            drape = 1.0 + 0.045 * math.sin(ang * 4.0 + tv * 5.0)
            shoulder_flare = 1.0 + 0.42 * (max(0.0, tv - 0.65) / 0.35) ** 1.6
            rx = 0.140 * shoulder_flare * drape
            ry = 0.145 * (1.0 + 0.20 * (tv ** 2.2)) * drape
            rz = 0.165
            x = p_head.x + sx_a * math.sin(th) * rx
            y = p_head.y + 0.015 + sy_a * math.sin(th) * ry
            z = p_head.z + 0.036 + math.cos(th) * rz - 0.045 * (tv ** 2.0)
            ring.append(bm_h.verts.new((x, y, z)))
        rings.append(ring)
    for iv in range(res_v):
        for iu in range(res_u - 1):
            bm_h.faces.new((rings[iv][iu], rings[iv][iu + 1], rings[iv + 1][iu + 1], rings[iv + 1][iu])).smooth = True
    bmesh.ops.solidify(bm_h, geom=list(bm_h.faces), thickness=0.007)
    bmesh.ops.recalc_face_normals(bm_h, faces=bm_h.faces)
    me_hood = bpy.data.meshes.new("LaoChen_HazmatHood_Mesh")
    bm_h.to_mesh(me_hood); bm_h.free()
    me_hood.materials.append(mat_upper)
    hood = bpy.data.objects.new("LaoChen_HazmatHood", me_hood)
    col.objects.link(hood)
    _attach_world_obj_to_bone(hood, arm, "mixamorig:Head")

    # 2. White Containment Rescue Helmet + Dual Side LEDs + Live Spot Headlamp
    mat_whelm = make_pbr_mat("LaoChen_WhiteHelmet_Mat", "#E2E6EA", roughness=0.30, bump_scale=35, bump_strength=0.04, coat=0.40)
    mat_visor = make_pbr_mat("LaoChen_VisorGlass_Mat", "#10161D", roughness=0.08, metallic=0.15, coat=0.85)
    mat_led = make_pbr_mat("LaoChen_HeadlampLED_Mat", "#F5FAFF", roughness=0.1, emission_hex="#E4F4FF", emission_strength=22.0)

    helm_root = bpy.data.objects.new("LaoChen_Helmet_Root", None)
    col.objects.link(helm_root)
    helm_root.location = (p_head.x, p_head.y, p_head.z + 0.048)

    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=18, radius=0.138, location=(0, 0, 0))
    hdome = bpy.context.active_object; hdome.name = "LaoChen_WhiteHelmet_Dome"
    bm = bmesh.new(); bm.from_mesh(hdome.data)
    del_v = [v for v in bm.verts if v.co.z < -0.02]
    if del_v:
        bmesh.ops.delete(bm, geom=del_v, context='VERTS')
    for v in bm.verts:
        v.co.y *= 1.12; v.co.z = (v.co.z + 0.02) * 0.94
    bmesh.ops.solidify(bm, geom=list(bm.faces), thickness=0.007)
    bm.to_mesh(hdome.data); bm.free()
    for p in hdome.data.polygons:
        p.use_smooth = True
    hdome.data.materials.append(mat_whelm)
    link_exclusive(hdome, col); hdome.parent = helm_root

    # Dual side LEDs + front headlamp housing (-Y front) — leave built-in sculpted gas mask lenses unobstructed!
    add_box(col, "LaoChen_HelmetStrap", (0.152, 0.030, 0.032), loc=(0, -0.140, 0.042), mat=mat_mask, parent=helm_root, bevel=0.005)
    add_cyl(col, "LaoChen_HeadlampLens", 0.022, 0.012, 18, loc=(0, -0.156, 0.042), rot=(math.radians(90), 0, 0), mat=mat_led, parent=helm_root)
    for sx in (-0.132, 0.132):
        add_cyl(col, f"LaoChen_SideTorch_{sx:+.2f}", 0.014, 0.055, 14, loc=(sx, -0.04, 0.025), rot=(math.radians(90), 0, 0), mat=mat_mask, parent=helm_root)
        add_cyl(col, f"LaoChen_SideLED_{sx:+.2f}", 0.010, 0.006, 14, loc=(sx, -0.070, 0.025), rot=(math.radians(90), 0, 0), mat=mat_led, parent=helm_root)

    ld = bpy.data.lights.new("LaoChen_Headlamp_Spot", type='SPOT')
    ld.energy = 260.0; ld.color = (0.88, 0.95, 1.0); ld.spot_size = math.radians(52.0); ld.spot_blend = 0.40
    lo = bpy.data.objects.new("LaoChen_Headlamp_Spot", ld)
    col.objects.link(lo); lo.parent = helm_root
    lo.location = (0, -0.165, 0.042); lo.rotation_euler = (math.radians(-90), 0, 0)
    _attach_world_obj_to_bone(helm_root, arm, "mixamorig:Head")

    # 3. Crisp Curved Back Stencil Patch (`异常封控 / 井下搜救三组`) on upper back (+Y side of Spine2!)
    mat_st_name = "LaoChen_BackStencil_Mat"
    if mat_st_name in bpy.data.materials:
        mat_st = bpy.data.materials[mat_st_name]
    else:
        mat_st = bpy.data.materials.new(mat_st_name)
        nt = mat_st.node_tree; bsdf = get_bsdf(nt)
        t_st = nt.nodes.new("ShaderNodeTexImage")
        t_st.image = bpy.data.images.load(stencil_tex, check_existing=True)
        nt.links.new(t_st.outputs["Color"], bsdf.inputs["Base Color"])
        bsdf.inputs["Roughness"].default_value = 0.58
        bsdf.inputs["Specular IOR Level"].default_value = 0.28

    bm_p = bmesh.new()
    uv_p = bm_p.loops.layers.uv.new("UVMap")
    nx, nz = 12, 8
    pw, ph = 0.31, 0.195  # Matches 884x560 (~1.58:1) stencil box aspect ratio cleanly!
    p_grid = []
    for iz in range(nz + 1):
        tz = iz / nz
        row = []
        for ix in range(nx + 1):
            tx = ix / nx
            ang = (tx - 0.5) * 0.72
            x = p_spine2.x + math.sin(ang) * (pw * 0.74)
            # Hug curved upper back surface (+Y) just outside hazmat torso
            y = p_spine2.y + 0.132 - (1.0 - math.cos(ang)) * 0.085 - 0.012 * ((tz - 0.5) ** 2)
            z = p_spine2.z - 0.030 + (tz - 0.5) * ph
            row.append(bm_p.verts.new((x, y, z)))
        p_grid.append(row)
    for iz in range(nz):
        for ix in range(nx):
            f = bm_p.faces.new((p_grid[iz][ix + 1], p_grid[iz][ix], p_grid[iz + 1][ix], p_grid[iz + 1][ix + 1]))
            f.smooth = True
            u0, u1 = 0.068 + 0.864 * (1.0 - (ix + 1) / nx), 0.068 + 0.864 * (1.0 - ix / nx)
            v0, v1 = 0.245 + 0.550 * (iz / nz), 0.245 + 0.550 * ((iz + 1) / nz)
            for lp, coord in zip(f.loops, [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]):
                lp[uv_p].uv = coord
    bmesh.ops.solidify(bm_p, geom=list(bm_p.faces), thickness=0.004)
    bmesh.ops.recalc_face_normals(bm_p, faces=bm_p.faces)
    me_st = bpy.data.meshes.new("LaoChen_BackStencil_Mesh")
    bm_p.to_mesh(me_st); bm_p.free()
    me_st.materials.append(mat_st)
    back_patch = bpy.data.objects.new("LaoChen_BackStencil_Patch", me_st)
    col.objects.link(back_patch)
    _attach_world_obj_to_bone(back_patch, arm, "mixamorig:Spine2")

    # 4. Industrial Emergency Search Chest Rig (non-military! Charcoal canvas + orange-red 3M reflective strips + radio)
    mat_rig = make_pbr_mat("LaoChen_ChestRig_Canvas_Mat", "#25292E", roughness=0.78, bump_scale=90, bump_strength=0.18)
    mat_3m = make_pbr_mat("LaoChen_3M_OrangeReflect_Mat", "#FF4E12", roughness=0.22, metallic=0.12, emission_hex="#FF5214", emission_strength=0.65, coat=0.5)
    mat_rad_led = make_pbr_mat("LaoChen_RadioLED_Mat", "#38FF64", roughness=0.2, emission_hex="#38FF64", emission_strength=8.0)

    rig_root = bpy.data.objects.new("LaoChen_EmergencyChestRig", None)
    col.objects.link(rig_root)
    rig_root.location = (p_spine2.x, p_spine2.y, p_spine2.z - 0.04)

    # Front chest harness panel (-Y side only -> keeps back 100% clean for `异常封控`!, pushed forward clear of torso)
    add_box(col, "ChestRig_FrontPanel", (0.28, 0.036, 0.21), loc=(0, -0.158, -0.03), mat=mat_rig, parent=rig_root, bevel=0.006)
    # Bright 3M reflective strips across chest & shoulders
    add_box(col, "ChestRig_ReflectBar_Top", (0.27, 0.008, 0.026), loc=(0, -0.178, 0.038), mat=mat_3m, parent=rig_root, bevel=0.002)
    add_box(col, "ChestRig_ReflectBar_Bot", (0.27, 0.008, 0.026), loc=(0, -0.178, -0.095), mat=mat_3m, parent=rig_root, bevel=0.002)
    # Two shoulder straps looping cleanly over trapezius & hooking low waist belt on sides
    for sx in (-0.105, 0.105):
        add_box(col, f"ChestRig_Strap_{sx:+.2f}", (0.048, 0.28, 0.016), loc=(sx, -0.02, 0.135), rot=(math.radians(8), 0, 0), mat=mat_rig, parent=rig_root, bevel=0.003)
        add_box(col, f"ChestRig_Strap3M_{sx:+.2f}", (0.032, 0.09, 0.006), loc=(sx, -0.115, 0.145), rot=(math.radians(28), 0, 0), mat=mat_3m, parent=rig_root)
    # Left shoulder radio handset + antenna + green status LED
    add_box(col, "ChestRig_RadioMic", (0.048, 0.028, 0.078), loc=(0.105, -0.164, 0.095), rot=(math.radians(-12), 0, math.radians(10)), mat=mat_mask, parent=rig_root, bevel=0.005)
    add_cyl(col, "ChestRig_RadioAntenna", 0.0035, 0.14, 10, loc=(0.122, -0.160, 0.185), mat=mat_mask, parent=rig_root)
    add_cyl(col, "ChestRig_RadioLED", 0.005, 0.006, 10, loc=(0.095, -0.179, 0.118), rot=(math.radians(90), 0, 0), mat=mat_rad_led, parent=rig_root)

    # Holstered Double-Barrel Flare Gun (right chest) + 2 Clipped Frag Grenades (left-center chest)
    build_double_flare_gun(col, "LaoChen_Holster_FlareGun", parent=rig_root,
                           loc=(-0.092, -0.188, -0.025), rot=(math.radians(-68), math.radians(12), math.radians(28)))
    build_frag_grenade(col, "LaoChen_Chest_Grenade_01", parent=rig_root,
                       loc=(0.036, -0.194, -0.035), rot=(0, 0, math.radians(-15)))
    build_frag_grenade(col, "LaoChen_Chest_Grenade_02", parent=rig_root,
                       loc=(0.108, -0.192, -0.035), rot=(0, 0, math.radians(12)))
    _attach_world_obj_to_bone(rig_root, arm, "mixamorig:Spine2")

    # 5. Torn Left Shoulder-Sleeve Alien Ichor Slash (organic slashed dark-crimson seam, keyframeable `Ichor_Glow`!)
    mat_ichor = make_pbr_mat("LaoChen_AlienIchor_Mat", "#420508", roughness=0.20, emission_hex="#D8320E", emission_strength=0.65, coat=0.88)
    for n in mat_ichor.node_tree.nodes:
        if n.type == 'BSDF_PRINCIPLED':
            vg = mat_ichor.node_tree.nodes.new("ShaderNodeValue")
            vg.name = "Ichor_Glow"; vg.label = "Ichor_Glow"; vg.outputs[0].default_value = 0.65
            mat_ichor.node_tree.links.new(vg.outputs[0], n.inputs["Emission Strength"])
    ichor_patch = add_box(col, "LaoChen_TornSleeve_Ichor", (0.088, 0.024, 0.012),
                          loc=(p_larm.x + 0.015, p_larm.y - 0.038, p_larm.z + 0.044),
                          rot=(math.radians(32), math.radians(-16), math.radians(18)), mat=mat_ichor, bevel=0.004)
    _attach_world_obj_to_bone(ichor_patch, arm, "mixamorig:LeftArm")

    # 6. Right-Hand Action Weapon Sockets (toggle visibility during S02/S04 firing & grenade throws!)
    # Pistol grip alignment in T-pose: barrel (-Y) along world -X (fingers), top (+Z) along world -Y (thumb)
    hand_fg = build_double_flare_gun(col, "LaoChen_Hand_FlareGun", loc=(p_rhand.x - 0.045, p_rhand.y - 0.015, p_rhand.z - 0.025),
                                     rot=(0, math.radians(90), math.radians(-90)))
    _attach_world_obj_to_bone(hand_fg, arm, "mixamorig:RightHand")
    hand_gr = build_frag_grenade(col, "LaoChen_Hand_Grenade", loc=(p_rhand.x - 0.02, p_rhand.y - 0.02, p_rhand.z - 0.01))
    _attach_world_obj_to_bone(hand_gr, arm, "mixamorig:RightHand")

    # Hide hand-held copies unless requested
    def set_vis(root_o, vis):
        for o in [root_o] + list(root_o.children_recursive):
            o.hide_viewport = not vis
            o.hide_render = not vis

    set_vis(hand_fg, equip_in_hand == "flare")
    set_vis(hand_gr, equip_in_hand == "grenade")

    # Apply requested world placement
    arm.location = location
    arm.rotation_euler = (math.radians(90.0) + rotation[0], rotation[1], rotation[2])
    bpy.context.view_layer.update()
    return arm


# ==============================================================================
# 3. SHOWCASE SCENE GENERATORS (`laochen_containment_rig.blend` & `ep03_props_showcase.blend`)
# ==============================================================================

def _init_clean_studio(world_hex="#101319"):
    bpy.ops.wm.read_factory_settings(use_empty=False)
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for c in list(bpy.data.collections):
        bpy.data.collections.remove(c)
    for m in list(bpy.data.materials):
        if m.users == 0:
            bpy.data.materials.remove(m)
    scene = bpy.context.scene
    scene.render.engine = 'BLENDER_EEVEE'
    scene.render.fps = 30
    scene.frame_start = 1
    scene.frame_end = 120
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1080
    scene.view_settings.view_transform = 'AgX'
    try:
        scene.view_settings.look = 'AgX - Medium High Contrast'
    except Exception:
        pass
    world = bpy.data.worlds.new("EP03_StudioWorld")
    scene.world = world
    bg = next((n for n in world.node_tree.nodes if n.type == 'BACKGROUND'), None)
    if bg:
        bg.inputs[0].default_value = hex_rgba(world_hex)
        bg.inputs[1].default_value = 0.45
    return scene


def _add_cam(col, name, loc, tgt, lens=45.0):
    cd = bpy.data.cameras.new(name); cd.lens = lens
    co = bpy.data.objects.new(name, cd); col.objects.link(co)
    co.location = loc
    co.rotation_euler = (Vector(tgt) - co.location).to_track_quat('-Z', 'Y').to_euler()
    return co


def _add_area(col, name, loc, rot_deg, energy, size=3.5, color=(1, 1, 1)):
    ld = bpy.data.lights.new(name, type='AREA')
    ld.shape = 'DISK'; ld.size = size; ld.energy = energy; ld.color = color
    lo = bpy.data.objects.new(name, ld); col.objects.link(lo)
    lo.location = loc; lo.rotation_euler = tuple(math.radians(a) for a in rot_deg)
    return lo


def _configure_ui(scene):
    for scr_name in ("Layout", "Animation"):
        scr = bpy.data.screens.get(scr_name)
        if not scr:
            continue
        for area in scr.areas:
            if area.type == 'VIEW_3D':
                sp = area.spaces.active
                sp.shading.type = 'RENDERED' if scr_name == 'Layout' else 'MATERIAL'
                sp.shading.use_scene_lights = True
                sp.shading.use_scene_world = True
                sp.region_3d.view_perspective = 'CAMERA'
                sp.overlay.show_relationship_lines = False


def build_laochen_showcase(skip_render=False):
    scene = _init_clean_studio("#12151C")
    col_ch = bpy.data.collections.new("01_LaoChen_Containment_Rig")
    col_st = bpy.data.collections.new("02_Studio_Stage_And_Cameras")
    scene.collection.children.link(col_ch)
    scene.collection.children.link(col_st)

    # Studio floor
    bpy.ops.mesh.primitive_plane_add(size=40.0, location=(0, 0, 0))
    fl = bpy.context.active_object; fl.name = "Studio_Floor"
    fl.data.materials.append(make_pbr_mat("Studio_Floor_Mat", "#181C24", roughness=0.84))
    link_exclusive(fl, col_st)

    _add_area(col_st, "Key_FrontLeft",  (-2.6, -3.2, 2.8), (54, 0, -38), 280.0, 3.0, (1.0, 0.96, 0.92))
    _add_area(col_st, "Fill_FrontRight",( 2.8, -2.6, 2.0), (66, 0,  46), 120.0, 3.5, (0.76, 0.86, 1.0))
    _add_area(col_st, "Back_KeyStencil",( 0.4,  3.2, 2.5), (60, 0, 172), 260.0, 3.2, (1.0, 0.94, 0.88))

    arm = build_laochen_rig_in_scene(col_ch, location=(0, 0, 0), rotation=(0, 0, 0), equip_in_hand=None)
    # Give Lao Chen a natural relaxed standing pose (arms down at sides, NOT stiff T-pose!) for clean preview!
    pb = arm.pose.bones
    for bn, degs in [
        ("mixamorig:LeftArm",      ( 0, 0,  58)),
        ("mixamorig:LeftForeArm",  ( 0, 14,  8)),
        ("mixamorig:RightArm",     ( 0, 0, -58)),
        ("mixamorig:RightForeArm", ( 0,-14, -8)),
    ]:
        if bn in pb:
            pb[bn].rotation_mode = 'XYZ'
            pb[bn].rotation_euler = tuple(math.radians(a) for a in degs)
    bpy.context.view_layer.update()

    cams = [
        _add_cam(col_st, "Cam_01_LaoChen_FrontFull",   ( 0.48, -3.75, 1.05), (0.0, 0.0, 0.96), lens=44.0),
        _add_cam(col_st, "Cam_02_LaoChen_BackStencil", (-0.18,  2.55, 1.28), (0.0, 0.0, 1.22), lens=52.0),
        _add_cam(col_st, "Cam_03_LaoChen_ChestGear",   (-0.22, -1.25, 1.30), (0.0, -0.10, 1.24), lens=58.0),
        _add_cam(col_st, "Cam_04_LaoChen_HoodHelmet",  ( 0.58, -1.05, 1.62), (0.0, 0.0, 1.56), lens=62.0),
    ]
    scene.camera = cams[0]
    _configure_ui(scene)
    try:
        bpy.ops.file.pack_all()
    except Exception:
        pass
    bpy.ops.wm.save_as_mainfile(filepath=OUT_LAOCHEN_BLEND, compress=True)
    print(f"[SAVED] {OUT_LAOCHEN_BLEND}")

    if not skip_render:
        scene.render.resolution_x = 960; scene.render.resolution_y = 540
        if hasattr(scene.eevee, "taa_render_samples"):
            scene.eevee.taa_render_samples = 16
        for i, cam in enumerate(cams, 1):
            scene.camera = cam
            out_p = os.path.join(PREVIEW_DIR, f"laochen_view_{i:02d}_{cam.name}.png")
            scene.render.filepath = out_p
            bpy.ops.render.render(write_still=True)
            print(f"  Rendered: {out_p}")
        scene.camera = cams[0]
        scene.render.resolution_x = 1920; scene.render.resolution_y = 1080
        bpy.ops.wm.save_as_mainfile(filepath=OUT_LAOCHEN_BLEND, compress=True)


def build_props_showcase(skip_render=False):
    scene = _init_clean_studio("#101218")
    col_pr = bpy.data.collections.new("01_EP03_Hero_Props")
    col_st = bpy.data.collections.new("02_Studio_Stage_And_Cameras")
    scene.collection.children.link(col_pr)
    scene.collection.children.link(col_st)

    bpy.ops.mesh.primitive_plane_add(size=40.0, location=(0, 0, 0))
    fl = bpy.context.active_object; fl.name = "Studio_Floor"
    fl.data.materials.append(make_pbr_mat("Props_Floor_Mat", "#14171F", roughness=0.82))
    link_exclusive(fl, col_st)

    _add_area(col_st, "Key_Props", (-3.5, -4.5, 4.2), (48, 0, -34), 480.0, 4.5, (1.0, 0.95, 0.90))
    _add_area(col_st, "Fill_Props",( 4.2, -3.8, 3.0), (58, 0,  42), 180.0, 5.0, (0.72, 0.84, 1.0))
    _add_area(col_st, "Rim_Props", ( 0.0,  4.2, 3.6), (54, 0, 180), 420.0, 5.5, (1.0, 0.80, 0.72))

    # Row 1 (Organic Crimson Props): Intact Heart, Shattered Heart + Shards, 3 Tissue Samples
    build_crimson_heart_intact(col_pr, "Prop_CrimsonHeart_Intact", loc=(-1.95, 0.4, 0.56), scale=1.0)
    build_crimson_heart_shattered(col_pr, "Prop_CrimsonHeart_Shattered", loc=(-0.70, 0.4, 0.52), scale=1.0)
    for i in range(4):
        build_crimson_shard(col_pr, f"Prop_CrimsonShard_{i + 1:02d}", seed=10 + i,
                            loc=(-0.95 + i * 0.22, -0.35 + (i % 2) * 0.14, 0.06),
                            rot=(0.3 * i, 0.5 * i, 0.8 * i))
    for i in range(3):
        build_tissue_sample(col_pr, f"Prop_TissueSample_{i + 1:02d}", seed=20 + i,
                            loc=(0.35 + i * 0.28, -0.15 + (i % 2) * 0.18, 0.09))

    # Row 2 (Lost Miner & Containment Gear): Cracked Helmet, Sledgehammer, Burnt Dynamite, Undertaker, Flare Gun, Grenades, 1998 Bio-Radar
    build_cracked_yellow_hardhat(col_pr, "Prop_Fallen_CrackedHardHat", loc=(-1.60, -0.85, 0.03),
                                 rot=(math.radians(18), math.radians(-24), math.radians(-145)), lamp_energy=140.0)
    build_sledgehammer(col_pr, "Prop_Sledgehammer", loc=(-0.95, -0.92, 0.045), rot=(math.radians(90), 0, math.radians(32)))
    build_burnt_dynamite_stub(col_pr, "Prop_BurntDynamite_Stub", loc=(-0.48, -0.95, 0.03), rot=(math.radians(90), 0, math.radians(-20)))
    build_undertaker_revolver(col_pr, "Prop_TheUndertaker_Revolver", loc=(-0.05, -0.92, 0.025), rot=(0, math.radians(90), math.radians(-18)))
    build_double_flare_gun(col_pr, "Prop_DoubleFlareGun", loc=(0.45, -0.90, 0.09), rot=(0, 0, math.radians(-25)))
    build_burning_flare(col_pr, "Prop_BurningFlare", loc=(0.75, -0.92, 0.025))
    build_frag_grenade(col_pr, "Prop_FragGrenade_01", loc=(1.02, -0.92, 0.048))
    build_frag_grenade(col_pr, "Prop_FragGrenade_02", loc=(1.15, -0.88, 0.048), rot=(0, 0, math.radians(65)))
    build_wall_bioradar_1998(col_pr, "Prop_WallBioRadar_1998", loc=(1.75, 0.10, 0.36), rot=(0, 0, math.radians(-18)))

    cams = [
        _add_cam(col_st, "Cam_01_Props_AllOverview",   ( 0.05, -3.85, 1.75), ( 0.00, -0.30, 0.32), lens=38.0),
        _add_cam(col_st, "Cam_02_Hearts_And_Samples",  (-0.85, -1.95, 0.92), (-0.85,  0.25, 0.42), lens=45.0),
        _add_cam(col_st, "Cam_03_MinerRelics_Weapons", (-0.25, -2.15, 0.72), (-0.15, -0.90, 0.08), lens=46.0),
        _add_cam(col_st, "Cam_04_BioRadar_CloseUp",    ( 1.55, -0.68, 0.40), ( 1.75,  0.10, 0.36), lens=56.0),
    ]
    scene.camera = cams[0]
    _configure_ui(scene)
    try:
        bpy.ops.file.pack_all()
    except Exception:
        pass
    bpy.ops.wm.save_as_mainfile(filepath=OUT_PROPS_BLEND, compress=True)
    print(f"[SAVED] {OUT_PROPS_BLEND}")

    if not skip_render:
        scene.render.resolution_x = 960; scene.render.resolution_y = 540
        if hasattr(scene.eevee, "taa_render_samples"):
            scene.eevee.taa_render_samples = 16
        for i, cam in enumerate(cams, 1):
            scene.camera = cam
            out_p = os.path.join(PREVIEW_DIR, f"props_view_{i:02d}_{cam.name}.png")
            scene.render.filepath = out_p
            bpy.ops.render.render(write_still=True)
            print(f"  Rendered: {out_p}")
        scene.camera = cams[0]
        scene.render.resolution_x = 1920; scene.render.resolution_y = 1080
        bpy.ops.wm.save_as_mainfile(filepath=OUT_PROPS_BLEND, compress=True)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    skip_render = ("--no-render" in argv)
    build_laochen_showcase(skip_render=skip_render)
    build_props_showcase(skip_render=skip_render)
    print("\nEP03 LAO CHEN RIG & HERO PROPS BUILD COMPLETE!")


if __name__ == "__main__":
    main()
