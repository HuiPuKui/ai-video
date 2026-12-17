"""
Skeletron (骷髅王) & Dungeon Guardian (地牢守卫者) — V5.0 Cinema / AAA Museum-Grade Sculpt + Terraria IK Rig
Episode: Terraria Reality Anomaly Archive #04 (Skeletron / Dungeon Guardian)
Blender: 5.0+ (EEVEE & Cycles dual-verified, 100% Bilibili/Douyin censorship-safe stylized ancient-dungeon bone)

V5.0 Complete Architectural & Sculpting Overhaul (fixing ALL V4 visual/anatomical defects):
  1. TRUE Dual-Piece Independent Skull (Cranium + Separate Anatomical U-Shaped Mandible — ZERO Cut Seams!):
     - Locks iconic front XZ silhouette & menacing expression to `official_sprites/Skeletron_Head.png`
     - TRUE HOLLOW DETACHED 3D ZYGOMATIC ARCHES spanning over deeply recessed Temporal Fossae (real open daylight tunnel!)
     - Authentic 3D Neurocranium with Occipital curve, Superior Nuchal Line, External Occipital Protuberance,
       bilateral Mastoid Processes, External Acoustic Meatus, TMJ Mandibular Fossae, Foramen Magnum & concave Hard Palate!
     - Smooth 64-segment Beveled Orbital & Piriform Carvers (`voxel_size=0.0085m`, ~135k verts):
       ZERO jagged dog-bitten eye rims! Deep recessed bone orbital walls + delicate Vomer septum + Nasal Conchae + Anterior Nasal Spine!
     - Completely independent U-shaped Anatomical Mandible with Mental Protuberance, Mental Foramina, Gonial Angles,
       flattened Ascending Rami, sharp Coronoid Processes tucking cleanly INSIDE the zygomatic arches, and Condyles
       pivoting cleanly inside the cranial TMJ fossae (ZERO tearing/splitting when jaw opens up to 30°!)
     - Real 3D carved Cranial Sutures (Coronal, Sagittal, Lambdoid, Squamous, Zygomaticofrontal), branching ancient
       battle fractures, chipped brow/cheek nicks, supraorbital notches, scalloped alveolar root ridges & bone porosity!
  2. Complete 24-Tooth Anatomical Dentition (12 Upper + 12 Lower):
     - Iconic Terraria front incisors + wicked curved fangs + premolars + deep multi-cusp molars along a true horseshoe arch!
     - Embedded roots, cervical neck tapering, labial enamel flutes, subtle wear/chips & root-to-tip baked patina!
  3. Anatomically Differentiated Dual-Shaft Arms (Separate UpperArm & Forearm — ZERO Clone Stamping & ZERO Joint Holes!):
     - Preserves classic `Arm_Bone.png` dual-shaft almond fenestration while giving UpperArm & Forearm distinct anatomy
     - UpperArm: bulbous Humeral Head + Greater/Lesser Tubercles + Bicipital Groove (no spoon-scooped oval holes!),
       asymmetric twisted cortical shafts with interosseous crests, distal Epicondyles + Trochlea/Capitulum + Olecranon Fossa
     - Forearm: interlocking Ulnar Olecranon Process + C-shaped Trochlear Notch + discoid Radial Head (wraps cleanly around
       Trochlea at ANY bend angle with ZERO black gap!), distal flared Radius/Ulna + Styloid Processes cradling the wrist!
  4. Museum-Grade Multi-Carpal Hands & Interlocking Articulated Phalanges (ZERO Soap-Bubble Wrists!):
     - 8 individually chiseled faceted Carpal bones (Scaphoid, Lunate, Triquetrum, Pisiform, Trapezium, Trapezoid,
       Capitate, Hamate with palmar hook!) arranged in a TRUE 3D Carpal Arch: domed dorsal masonry vs concave Palmar Carpal Tunnel!
     - 5 slender hourglass Metacarpals with wide open interosseous daylight gaps & bicondylar MCP knuckle heads
     - 14 interlocking Phalanges: concave proximal articular bases + bicondylar trochlear pulley heads + curved bony claw tips!
  5. Pure-NumPy Pre-Baked Multi-Scale 3D Curvature / Cavity / Patina Vertex Attributes (EEVEE + Cycles 100% Parity!):
     - Solves EEVEE's broken `Geometry->Pointiness`! Every suture, fracture, bone ridge, tooth socket & knuckle edge gets
       razor-sharp Substance-Painter-grade edge wear, deep crevice ink, upward dungeon lichen/dust & cortical/spongy roughness breakup!
"""

import math
import os
import sys
import bpy
import bmesh
import numpy as np
from mathutils import Vector, Euler, Matrix

_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
_CANDIDATE_EP = os.path.dirname(_THIS_DIR)
if os.path.basename(_CANDIDATE_EP) == "terraria-archive-04-skeletron":
    EP_DIR = _CANDIDATE_EP
else:
    EP_DIR = os.path.join(os.path.dirname(os.path.dirname(_THIS_DIR)), "episodes", "terraria-archive-04-skeletron")
    if not os.path.isdir(EP_DIR):
        EP_DIR = _THIS_DIR

SPRITES_DIR = os.path.join(EP_DIR, "official_sprites")
MODELS_DIR = os.path.join(EP_DIR, "models")
PREVIEW_DIR = os.path.join(EP_DIR, "previews")
os.makedirs(MODELS_DIR, exist_ok=True)
os.makedirs(PREVIEW_DIR, exist_ok=True)

OUT_SHOWCASE_BLEND = os.path.join(MODELS_DIR, "skeletron_showcase.blend")


# ==============================================================================
# 0. VECTORIZED NOISE, GEOMETRY PRIMITIVES & CURVATURE ATTRIBUTE BAKER
# ==============================================================================

def hex_rgba(h, a=1.0):
    s = h.lstrip('#')
    r, g, b = int(s[0:2], 16) / 255.0, int(s[2:4], 16) / 255.0, int(s[4:6], 16) / 255.0
    lin = lambda c: c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return (lin(r), lin(g), lin(b), a)


def np_smoothstep(e0, e1, x):
    denom = e1 - e0
    if isinstance(denom, np.ndarray):
        denom = np.where(np.abs(denom) < 1e-6, 1e-6, denom)
    elif abs(denom) < 1e-6:
        denom = 1e-6
    t = np.clip((x - e0) / denom, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def np_hash3(ix, iy, iz):
    n = (ix.astype(np.int64) * 374761393
         + iy.astype(np.int64) * 668265263
         + iz.astype(np.int64) * 2147483647) & 0xFFFFFFFF
    n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
    n = (n ^ (n >> 16)) & 0x7FFFFFFF
    return (n.astype(np.float64) / 0x7FFFFFFF) * 2.0 - 1.0


def np_vnoise3(x, y, z):
    ix = np.floor(x).astype(np.int64)
    iy = np.floor(y).astype(np.int64)
    iz = np.floor(z).astype(np.int64)
    fx = x - ix
    fy = y - iy
    fz = z - iz
    ux = fx * fx * (3.0 - 2.0 * fx)
    uy = fy * fy * (3.0 - 2.0 * fy)
    uz = fz * fz * (3.0 - 2.0 * fz)

    c000 = np_hash3(ix, iy, iz)
    c100 = np_hash3(ix + 1, iy, iz)
    c010 = np_hash3(ix, iy + 1, iz)
    c110 = np_hash3(ix + 1, iy + 1, iz)
    c001 = np_hash3(ix, iy, iz + 1)
    c101 = np_hash3(ix + 1, iy, iz + 1)
    c011 = np_hash3(ix, iy + 1, iz + 1)
    c111 = np_hash3(ix + 1, iy + 1, iz + 1)

    x00 = c000 + (c100 - c000) * ux
    x10 = c010 + (c110 - c010) * ux
    x01 = c001 + (c101 - c001) * ux
    x11 = c011 + (c111 - c011) * ux
    y0 = x00 + (x10 - x00) * uy
    y1 = x01 + (x11 - x01) * uy
    return y0 + (y1 - y0) * uz


def np_fbm3(x, y, z, octaves=4):
    v = np.zeros_like(x, dtype=np.float64)
    amp = 0.55
    freq = 1.0
    for _ in range(octaves):
        v += amp * np_vnoise3(x * freq, y * freq, z * freq)
        freq *= 2.11
        amp *= 0.48
    return v


def np_ridged3(x, y, z, octaves=3):
    v = np.zeros_like(x, dtype=np.float64)
    amp = 0.55
    freq = 1.0
    for _ in range(octaves):
        r = 1.0 - np.abs(np_vnoise3(x * freq, y * freq, z * freq))
        v += amp * (r ** 2.2)
        freq *= 2.05
        amp *= 0.45
    return v


def get_bsdf(nt):
    for n in nt.nodes:
        if n.type == 'BSDF_PRINCIPLED':
            return n
    bsdf = nt.nodes.new('ShaderNodeBsdfPrincipled')
    out = next((n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL'), None)
    if out is None:
        out = nt.nodes.new('ShaderNodeOutputMaterial')
    nt.links.new(bsdf.outputs[0], out.inputs[0])
    return bsdf


def set_smooth(mesh):
    n_polys = len(mesh.polygons)
    if n_polys > 0:
        mesh.polygons.foreach_set("use_smooth", [True] * n_polys)
    mesh.update()


def assign_obj_material(ob, mat):
    if len(ob.data.materials) == 0:
        ob.data.materials.append(mat)
    else:
        ob.data.materials[0] = mat
    ob.material_slots[0].link = 'OBJECT'
    ob.material_slots[0].material = mat


def parent_to_bone(child_obj, arm_obj, bone_name, mesh_in_armature_space=False):
    child_obj.parent = arm_obj
    child_obj.parent_type = 'BONE'
    child_obj.parent_bone = bone_name
    bone = arm_obj.data.bones[bone_name]
    if mesh_in_armature_space:
        bone_tail_mat = bone.matrix_local @ Matrix.Translation((0.0, bone.length, 0.0))
        child_obj.matrix_parent_inverse = bone_tail_mat.inverted() @ Matrix.Translation(bone.head_local)
    else:
        child_obj.matrix_parent_inverse = Matrix.Translation((0.0, -bone.length, 0.0))


def _make_temp_obj(name, bm):
    mesh = bpy.data.meshes.new(name + "_tmp_m")
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    ob = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def _apply_modifiers_to_mesh(ob, new_mesh_name):
    deps = bpy.context.evaluated_depsgraph_get()
    ob_eval = ob.evaluated_get(deps)
    mesh = bpy.data.meshes.new_from_object(ob_eval)
    mesh.name = new_mesh_name
    set_smooth(mesh)
    return mesh


def _cleanup_temp_objs(objs):
    for ob in objs:
        if ob is None:
            continue
        m = ob.data
        bpy.data.objects.remove(ob, do_unlink=True)
        if m and m.users == 0:
            bpy.data.meshes.remove(m)


def _add_ellipsoid(bm, center, radii, subdiv=3, rot_deg=(0, 0, 0)):
    rot_m = Euler(tuple(math.radians(a) for a in rot_deg), 'XYZ').to_matrix().to_4x4()
    mat = Matrix.Translation(center) @ rot_m @ Matrix.Diagonal((radii[0], radii[1], radii[2], 1.0))
    bmesh.ops.create_icosphere(bm, subdivisions=subdiv, radius=1.0, matrix=mat)


def _add_beveled_box(bm, center, size, rot_deg=(0, 0, 0), bevel_w=0.025, segments=2):
    rot_m = Euler(tuple(math.radians(a) for a in rot_deg), 'XYZ').to_matrix().to_4x4()
    mat = Matrix.Translation(center) @ rot_m @ Matrix.Diagonal((size[0], size[1], size[2], 1.0))
    ret = bmesh.ops.create_cube(bm, size=1.0, matrix=mat)
    verts = ret['verts']
    edges = list({e for v in verts for e in v.link_edges})
    bmesh.ops.bevel(bm, geom=edges, offset=bevel_w, segments=segments, affect='EDGES', clamp_overlap=True)


def _add_faceted_carpal_stone(bm, center, size, rot_deg=(0, 0, 0), bevel_w=0.022, seed=0.0):
    """Create an organic osteological carpal stone (rounded-faceted bone pebble — neither soap bubble nor Lego brick!)."""
    rot_m = Euler(tuple(math.radians(a) for a in rot_deg), 'XYZ').to_matrix().to_4x4()
    mat = Matrix.Translation(center) @ rot_m @ Matrix.Diagonal((size[0], size[1], size[2], 1.0))
    ret = bmesh.ops.create_cube(bm, size=1.0, matrix=mat)
    verts = ret['verts']
    edges = list({e for v in verts for e in v.link_edges})
    # Generous rounded osteological bevel (3 segments) + organic bone spherization
    max_bev = min(size[0], size[1], size[2]) * 0.34
    res = bmesh.ops.bevel(bm, geom=edges, offset=min(bevel_w * 1.45, max_bev), segments=3, affect='EDGES', clamp_overlap=True)
    c_vec = Vector(center)
    inv_rot = rot_m.inverted()
    for v in res.get('verts', []):
        if not v.is_valid:
            continue
        d = v.co - c_vec
        # Gently pull cube corners toward an organic osteological bone pebble while preserving subtle facets
        dl = inv_rot @ d
        nx = dl.x / max(size[0] * 0.5, 1e-4)
        ny = dl.y / max(size[1] * 0.5, 1e-4)
        nz = dl.z / max(size[2] * 0.5, 1e-4)
        r_len = math.sqrt(nx * nx + ny * ny + nz * nz)
        sph_blend = 1.0 / max(r_len, 0.85)
        factor = 0.58 + 0.42 * sph_blend
        warp = 1.0 + 0.09 * math.sin(dl.x * 26.0 + seed) * math.cos(dl.y * 24.0 - seed * 1.3)
        v.co = c_vec + d * (factor * warp)


def _add_tube_spline(bm, pts_r, n_ring=16, squash_z=1.0, flute_amp=0.0, flute_freq=4,
                     tri_crest=0.0, crest_angle=0.0, sq_exp=0.84, ref_up=None):
    """
    Sweep an anatomical bone tube along [(Vector, rx, rz), ...] with optional triangular
    interosseous crest (`tri_crest`) and longitudinal bone flutes (`flute_amp`).
    """
    rings = []
    n_pts = len(pts_r)
    prev_right = None
    for i, (pos, rx, rz) in enumerate(pts_r):
        if i == 0:
            tan = (pts_r[1][0] - pos).normalized()
        elif i == n_pts - 1:
            tan = (pos - pts_r[-2][0]).normalized()
        else:
            tan = (pts_r[i + 1][0] - pts_r[i - 1][0]).normalized()

        if prev_right is None:
            ref = Vector((0.0, 0.0, 1.0)) if ref_up is None else Vector(ref_up).normalized()
            if abs(tan.dot(ref)) > 0.92:
                ref = Vector((0.0, -1.0, 0.0))
            right = tan.cross(ref).normalized()
        else:
            # Parallel transport frame to prevent twist artifacts along curved bones!
            right = (prev_right - tan * prev_right.dot(tan))
            if right.length < 1e-5:
                right = tan.cross(Vector((0.0, 0.0, 1.0)))
            right.normalize()
        prev_right = right
        up_o = right.cross(tan).normalized()

        t = i / max(n_pts - 1, 1)
        mid_w = math.sin(t * math.pi)
        ring = []
        for r in range(n_ring):
            a = 2.0 * math.pi * r / n_ring
            ca, sa = math.cos(a), math.sin(a)
            flute = 1.0 + flute_amp * math.sin(flute_freq * a + t * 1.8) * mid_w
            crest = 1.0 + tri_crest * (max(0.0, math.cos(a - crest_angle)) ** 3.0) * mid_w
            sq_c = math.copysign(abs(ca) ** sq_exp, ca) * rx * flute * crest
            sq_s = math.copysign(abs(sa) ** sq_exp, sa) * rz * squash_z * flute * crest
            ring.append(bm.verts.new(pos + right * sq_c + up_o * sq_s))
        rings.append(ring)

    for i in range(n_pts - 1):
        for r in range(n_ring):
            r2 = (r + 1) % n_ring
            bm.faces.new((rings[i][r], rings[i][r2], rings[i + 1][r2], rings[i + 1][r]))
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])


def _smooth_closed_poly_2d(pts, subdivisions=3):
    """Chaikin corner-cutting subdivision for silky-smooth organic 2D aperture contours (ZERO jagged corners!)."""
    cur = list(pts)
    for _ in range(subdivisions):
        nxt = []
        n = len(cur)
        for i in range(n):
            p0 = cur[i]
            p1 = cur[(i + 1) % n]
            nxt.append((0.75 * p0[0] + 0.25 * p1[0], 0.75 * p0[1] + 0.25 * p1[1]))
            nxt.append((0.25 * p0[0] + 0.75 * p1[0], 0.25 * p0[1] + 0.75 * p1[1]))
        cur = nxt
    return cur


def _create_beveled_organic_carver(name, poly_xz, y_slices, center_xz):
    """
    Create a 100% manifold, guaranteed outward-normal organic lofted Boolean carver along Y.
    Uses clean triangle-fan endcaps (ZERO concave N-gons!) and explicit signed-volume verification
    so Blender's EXACT Boolean NEVER flips inside-out!
    """
    smooth_poly = _smooth_closed_poly_2d(poly_xz, subdivisions=3)
    cx, cz = center_xz
    # Ensure consistent CCW winding in XZ plane before lofting
    area2 = 0.0
    n = len(smooth_poly)
    for i in range(n):
        x0, z0 = smooth_poly[i]
        x1, z1 = smooth_poly[(i + 1) % n]
        area2 += x0 * z1 - x1 * z0
    if area2 < 0.0:
        smooth_poly = list(reversed(smooth_poly))

    bm = bmesh.new()
    rings = []
    for (yy, sx, sz, ox, oz) in y_slices:
        ring = []
        for (px, pz) in smooth_poly:
            x = cx + ox + (px - cx) * sx
            z = cz + oz + (pz - cz) * sz
            ring.append(bm.verts.new((x, yy, z)))
        rings.append(ring)

    for i in range(len(rings) - 1):
        for k in range(n):
            k2 = (k + 1) % n
            bm.faces.new((rings[i][k], rings[i + 1][k], rings[i + 1][k2], rings[i][k2]))

    # Clean triangulated star endcaps (100% safe for concave inverted-heart nasal contours!)
    y0, sx0, sz0, ox0, oz0 = y_slices[0]
    y1, sx1, sz1, ox1, oz1 = y_slices[-1]
    c_front = bm.verts.new((cx + ox0, y0, cz + oz0))
    c_back = bm.verts.new((cx + ox1, y1, cz + oz1))
    for k in range(n):
        k2 = (k + 1) % n
        bm.faces.new((c_front, rings[0][k], rings[0][k2]))
        bm.faces.new((c_back, rings[-1][k2], rings[-1][k]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    # Explicit signed-volume check guarantees outward-facing normals for EXACT Boolean!
    if bm.calc_volume(signed=True) < 0.0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces)
    return _make_temp_obj(name, bm)


def bake_bone_vertex_attributes(mesh, extra_crevice=None, extra_porous=None,
                                macro_tone_fn=None, curvature_scale=28.0, diffuse_iters=4):
    """
    Pure-NumPy Multi-Scale 3D Geometric Curvature, Cavity & Patina Baker!
    Writes TWO high-precision FLOAT_COLOR point attributes onto `mesh`:
      - `Bone_Wear` (R=convex edge wear, G=concave crevice/suture/crack cavity, B=carved feature mask)
      - `Bone_Patina` (R=upward dust/lichen mask, G=macro anatomical tone gradient, B=porous roughness mask)
    Works identically in EEVEE AND Cycles (100% replaces Cycles-only Geometry->Pointiness!).
    """
    n_v = len(mesh.vertices)
    if n_v == 0:
        return
    co = np.empty(n_v * 3, dtype=np.float64)
    no = np.empty(n_v * 3, dtype=np.float64)
    mesh.vertices.foreach_get("co", co)
    mesh.vertices.foreach_get("normal", no)
    pts = co.reshape((n_v, 3))
    nrms = no.reshape((n_v, 3))

    n_e = len(mesh.edges)
    if n_e > 0:
        ev = np.empty(n_e * 2, dtype=np.int32)
        mesh.edges.foreach_get("vertices", ev)
        e0 = ev[0::2]
        e1 = ev[1::2]

        # 1-ring mean neighbor position -> fine sharp discrete mean curvature H_fine
        nbr_sum = np.zeros_like(pts)
        deg = np.zeros(n_v, dtype=np.float64)
        np.add.at(nbr_sum, e0, pts[e1])
        np.add.at(nbr_sum, e1, pts[e0])
        np.add.at(deg, e0, 1.0)
        np.add.at(deg, e1, 1.0)
        deg = np.maximum(deg, 1.0)
        mean_nbr = nbr_sum / deg[:, None]
        # Signed normal curvature: >0 on convex ridges, <0 in concave grooves/cracks!
        h_fine = -np.sum((mean_nbr - pts) * nrms, axis=1)

        # Multi-scale diffused curvature (captures broader brow shelves, cheekbones, sockets, knuckles)
        p_diff = mean_nbr.copy()
        for _ in range(diffuse_iters):
            s_d = np.zeros_like(pts)
            np.add.at(s_d, e0, p_diff[e1])
            np.add.at(s_d, e1, p_diff[e0])
            p_diff = s_d / deg[:, None]
        h_broad = -np.sum((p_diff - pts) * nrms, axis=1)
    else:
        h_fine = np.zeros(n_v, dtype=np.float64)
        h_broad = np.zeros(n_v, dtype=np.float64)

    # Combine fine sharp ridges + broad anatomical planes
    convex_raw = np.clip(h_fine * (curvature_scale * 1.35) + h_broad * (curvature_scale * 0.45), 0.0, 2.5)
    concave_raw = np.clip((-h_fine) * (curvature_scale * 1.55) + (-h_broad) * (curvature_scale * 0.55), 0.0, 2.5)

    wear_r = np.clip(np_smoothstep(0.06, 0.85, convex_raw), 0.0, 1.0)
    cavity_g = np.clip(np_smoothstep(0.05, 0.80, concave_raw), 0.0, 1.0)

    feat_b = np.zeros(n_v, dtype=np.float64)
    if extra_crevice is not None:
        ec = np.clip(extra_crevice, 0.0, 1.0)
        cavity_g = np.clip(np.maximum(cavity_g, ec * 0.96), 0.0, 1.0)
        feat_b = ec

    # Upward moss/dust patina (modulated by micro noise so it looks organic, never uniform!)
    x, y, z = pts[:, 0], pts[:, 1], pts[:, 2]
    n_pat = 0.5 + 0.5 * np_fbm3(x * 3.2 + 0.7, y * 3.2 - 1.1, z * 3.2 + 0.4, octaves=3)
    up_moss = np.clip(np_smoothstep(0.28, 0.88, nrms[:, 2]) * np_smoothstep(0.32, 0.76, n_pat), 0.0, 1.0)
    # Recessed upward ledges gather extra dust/lichen
    up_moss = np.clip(up_moss * (0.55 + 0.75 * cavity_g), 0.0, 1.0)

    if macro_tone_fn is not None:
        macro_g = np.clip(macro_tone_fn(pts, nrms), 0.0, 1.0)
    else:
        z_min, z_max = z.min(), z.max()
        z_norm = (z - z_min) / max(z_max - z_min, 1e-4)
        macro_g = np.clip(0.35 + 0.55 * z_norm, 0.0, 1.0)

    if extra_porous is not None:
        porous_b = np.clip(extra_porous, 0.0, 1.0)
    else:
        porous_b = np.clip(0.18 + 0.55 * cavity_g, 0.0, 1.0)

    # Write FLOAT_COLOR attributes
    for attr_name, ch0, ch1, ch2 in [
        ("Bone_Wear", wear_r, cavity_g, feat_b),
        ("Bone_Patina", up_moss, macro_g, porous_b),
    ]:
        if attr_name in mesh.color_attributes:
            mesh.color_attributes.remove(mesh.color_attributes[attr_name])
        attr = mesh.color_attributes.new(name=attr_name, type='FLOAT_COLOR', domain='POINT')
        rgba = np.ones((n_v, 4), dtype=np.float32)
        rgba[:, 0] = ch0.astype(np.float32)
        rgba[:, 1] = ch1.astype(np.float32)
        rgba[:, 2] = ch2.astype(np.float32)
        attr.data.foreach_set("color", rgba.ravel())

    mesh.update()


# ==============================================================================
# 1. CINEMA / AAA DUNGEON-BONE SHADERS (BAKED CURVATURE + DUAL AO + MICRO GRAIN)
# ==============================================================================

def build_cinema_bone_materials_v5(prefix="Skeletron"):
    """
    Cinema / AAA Mega-Scale Ancient Dungeon Bone Shaders (EEVEE & Cycles 100% Parity!):
      - Reads baked `Bone_Wear` (R=convex wear, G=concave sutures/cracks/pockets, B=deep feature mask)
      - Reads baked `Bone_Patina` (R=upward moss/dust, G=macro tone gradient, B=spongy/cortical roughness)
      - Combines Dual-Scale Ambient Occlusion (`0.42m` macro + `0.08m` micro) with baked geometric cavity
      - Exact Terraria Skeletron olive-ivory ancient bone palette (`#14150D` -> `#5E6044` -> `#9FA078` -> `#DCD9B4` -> `#F2F0CD`)
      - Multi-scale procedural Haversian bone grain + spongy trabecular pores + fine weathered crazing Bump!
    """
    mats = {}

    # --------------------------------------------------------------------------
    # 1) Main Ancient Dungeon Bone Material
    # --------------------------------------------------------------------------
    mat_bone = bpy.data.materials.new(f"{prefix}_CinemaBone_Mat")
    nt = mat_bone.node_tree
    nt.nodes.clear()

    out = nt.nodes.new('ShaderNodeOutputMaterial')
    bsdf = nt.nodes.new('ShaderNodeBsdfPrincipled')
    nt.links.new(bsdf.outputs[0], out.inputs[0])

    tex_coord = nt.nodes.new('ShaderNodeTexCoord')

    # Read pre-baked geometric attributes (100% sharp in EEVEE & Cycles!)
    attr_wear = nt.nodes.new('ShaderNodeAttribute')
    attr_wear.attribute_name = "Bone_Wear"
    sep_wear = nt.nodes.new('ShaderNodeSeparateColor')
    nt.links.new(attr_wear.outputs['Color'], sep_wear.inputs['Color'])
    # R = convex edge wear, G = concave crevice cavity, B = carved suture/crack mask

    attr_pat = nt.nodes.new('ShaderNodeAttribute')
    attr_pat.attribute_name = "Bone_Patina"
    sep_pat = nt.nodes.new('ShaderNodeSeparateColor')
    nt.links.new(attr_pat.outputs['Color'], sep_pat.inputs['Color'])
    # R = upward moss/dust, G = macro anatomical tone, B = porous bone mask

    # Dual-Scale Ambient Occlusion (macro cavity shadows + tight joint occlusion)
    ao_macro = nt.nodes.new('ShaderNodeAmbientOcclusion')
    ao_macro.samples = 16
    ao_macro.only_local = True
    ao_macro.inputs['Distance'].default_value = 0.44

    ao_micro = nt.nodes.new('ShaderNodeAmbientOcclusion')
    ao_micro.samples = 16
    ao_micro.only_local = True
    ao_micro.inputs['Distance'].default_value = 0.085

    ao_prod = nt.nodes.new('ShaderNodeMath')
    ao_prod.operation = 'MULTIPLY'
    nt.links.new(ao_macro.outputs['AO'], ao_prod.inputs[0])
    nt.links.new(ao_micro.outputs['AO'], ao_prod.inputs[1])

    ramp_ao = nt.nodes.new('ShaderNodeValToRGB')
    ramp_ao.color_ramp.elements[0].position = 0.14
    ramp_ao.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
    ramp_ao.color_ramp.elements[1].position = 0.85
    ramp_ao.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)
    nt.links.new(ao_prod.outputs[0], ramp_ao.inputs['Fac'])

    # Combine AO darkness with baked geometric Cavity (G) so EVERY suture, crack & pocket is razor-inked!
    inv_cav = nt.nodes.new('ShaderNodeMath')
    inv_cav.operation = 'SUBTRACT'
    inv_cav.inputs[0].default_value = 1.0
    nt.links.new(sep_wear.outputs['Green'], inv_cav.inputs[1])

    cav_pow = nt.nodes.new('ShaderNodeMath')
    cav_pow.operation = 'POWER'
    cav_pow.inputs[1].default_value = 1.35
    nt.links.new(inv_cav.outputs[0], cav_pow.inputs[0])

    occ_total = nt.nodes.new('ShaderNodeMath')
    occ_total.operation = 'MULTIPLY'
    nt.links.new(ramp_ao.outputs['Color'], occ_total.inputs[0])
    nt.links.new(cav_pow.outputs[0], occ_total.inputs[1])

    # Multi-scale procedural mineral mottling & fibrous Haversian bone grain
    noise_macro = nt.nodes.new('ShaderNodeTexNoise')
    noise_macro.inputs['Scale'].default_value = 2.4
    noise_macro.inputs['Detail'].default_value = 10.0
    noise_macro.inputs['Roughness'].default_value = 0.65
    nt.links.new(tex_coord.outputs['Object'], noise_macro.inputs['Vector'])

    noise_med = nt.nodes.new('ShaderNodeTexNoise')
    noise_med.inputs['Scale'].default_value = 9.5
    noise_med.inputs['Detail'].default_value = 9.0
    noise_med.inputs['Roughness'].default_value = 0.70
    nt.links.new(tex_coord.outputs['Object'], noise_med.inputs['Vector'])

    map_grain = nt.nodes.new('ShaderNodeMapping')
    map_grain.inputs['Scale'].default_value = (1.4, 0.42, 1.4)
    nt.links.new(tex_coord.outputs['Object'], map_grain.inputs['Vector'])

    noise_grain = nt.nodes.new('ShaderNodeTexNoise')
    noise_grain.inputs['Scale'].default_value = 44.0
    noise_grain.inputs['Detail'].default_value = 12.0
    noise_grain.inputs['Roughness'].default_value = 0.74
    nt.links.new(map_grain.outputs['Vector'], noise_grain.inputs['Vector'])

    # Micro trabecular bone pores (Voronoi F1 subtle pitting in porous regions!)
    vor_pores = nt.nodes.new('ShaderNodeTexVoronoi')
    vor_pores.inputs['Scale'].default_value = 68.0
    vor_pores.inputs['Randomness'].default_value = 0.85
    nt.links.new(tex_coord.outputs['Object'], vor_pores.inputs['Vector'])

    ramp_pores = nt.nodes.new('ShaderNodeValToRGB')
    ramp_pores.color_ramp.elements[0].position = 0.0
    ramp_pores.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
    ramp_pores.color_ramp.elements[1].position = 0.36
    ramp_pores.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)
    nt.links.new(vor_pores.outputs['Distance'], ramp_pores.inputs['Fac'])

    # Macro bone color driver: mix procedural blotches with anatomical macro height gradient (`Bone_Patina.G`)
    tone_mix = nt.nodes.new('ShaderNodeMath')
    tone_mix.operation = 'MULTIPLY_ADD'
    tone_mix.inputs[1].default_value = 0.52
    nt.links.new(noise_macro.outputs['Fac'], tone_mix.inputs[0])

    tone_pat = nt.nodes.new('ShaderNodeMath')
    tone_pat.operation = 'MULTIPLY'
    tone_pat.inputs[1].default_value = 0.48
    nt.links.new(sep_pat.outputs['Green'], tone_pat.inputs[0])
    nt.links.new(tone_pat.outputs[0], tone_mix.inputs[2])

    ramp_base = nt.nodes.new('ShaderNodeValToRGB')
    ramp_base.color_ramp.elements[0].position = 0.22
    ramp_base.color_ramp.elements[0].color = hex_rgba("#595A3E")  # Deep weathered dungeon olive-khaki
    e_m1 = ramp_base.color_ramp.elements.new(0.48)
    e_m1.color = hex_rgba("#999870")                              # Classic Terraria aged bone midtone
    e_m2 = ramp_base.color_ramp.elements.new(0.74)
    e_m2.color = hex_rgba("#CCC9A2")                              # Sun-bleached ancient bone
    ramp_base.color_ramp.elements[3].position = 0.92
    ramp_base.color_ramp.elements[3].color = hex_rgba("#E4E1BF")  # Pale ivory dome highlight
    nt.links.new(tone_mix.outputs[0], ramp_base.inputs['Fac'])

    # Mineral stain mottling (weathered Terraria olive-khaki dungeon patina!)
    ramp_blotch = nt.nodes.new('ShaderNodeValToRGB')
    ramp_blotch.color_ramp.elements[0].position = 0.36
    ramp_blotch.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
    ramp_blotch.color_ramp.elements[1].position = 0.74
    ramp_blotch.color_ramp.elements[1].color = (0.54, 0.54, 0.54, 1.0)
    nt.links.new(noise_med.outputs['Fac'], ramp_blotch.inputs['Fac'])

    mix_blotch = nt.nodes.new('ShaderNodeMix')
    mix_blotch.data_type = 'RGBA'
    mix_blotch.inputs['B'].default_value = hex_rgba("#3B3E27")
    nt.links.new(ramp_blotch.outputs['Color'], mix_blotch.inputs['Factor'])
    nt.links.new(ramp_base.outputs['Color'], mix_blotch.inputs['A'])

    # Subtle upward ancient dungeon moss / crypt dust patina (`Bone_Patina.R`)
    moss_fac = nt.nodes.new('ShaderNodeMath')
    moss_fac.operation = 'MULTIPLY'
    moss_fac.inputs[1].default_value = 0.58
    nt.links.new(sep_pat.outputs['Red'], moss_fac.inputs[0])

    mix_moss = nt.nodes.new('ShaderNodeMix')
    mix_moss.data_type = 'RGBA'
    mix_moss.inputs['B'].default_value = hex_rgba("#384228")  # Damp crypt olive-lichen patina
    nt.links.new(moss_fac.outputs[0], mix_moss.inputs['Factor'])
    nt.links.new(mix_blotch.outputs['Result'], mix_moss.inputs['A'])

    # Deep crevice, cranial suture & fracture grime shading (`occ_total`)
    mix_occ = nt.nodes.new('ShaderNodeMix')
    mix_occ.data_type = 'RGBA'
    mix_occ.inputs['A'].default_value = hex_rgba("#12130B")  # Deep inked dungeon crevice grime!
    nt.links.new(occ_total.outputs[0], mix_occ.inputs['Factor'])
    nt.links.new(mix_moss.outputs['Result'], mix_occ.inputs['B'])

    # Extra-crisp suture & fracture ink (`Bone_Wear.B`)
    suture_fac = nt.nodes.new('ShaderNodeMath')
    suture_fac.operation = 'MULTIPLY'
    suture_fac.inputs[1].default_value = 0.85
    nt.links.new(sep_wear.outputs['Blue'], suture_fac.inputs[0])

    mix_suture = nt.nodes.new('ShaderNodeMix')
    mix_suture.data_type = 'RGBA'
    mix_suture.inputs['B'].default_value = hex_rgba("#0E0F09")
    nt.links.new(suture_fac.outputs[0], mix_suture.inputs['Factor'])
    nt.links.new(mix_occ.outputs['Result'], mix_suture.inputs['A'])

    # Crisp Chiseled Convex Edge Wear Highlight (`Bone_Wear.R` -> works 100% in EEVEE!)
    wear_fac = nt.nodes.new('ShaderNodeMath')
    wear_fac.operation = 'MULTIPLY'
    wear_fac.inputs[1].default_value = 0.56
    nt.links.new(sep_wear.outputs['Red'], wear_fac.inputs[0])

    mix_edge = nt.nodes.new('ShaderNodeMix')
    mix_edge.data_type = 'RGBA'
    mix_edge.inputs['B'].default_value = hex_rgba("#F2F0CE")  # Worn pale fossilized ivory ridge!
    nt.links.new(wear_fac.outputs[0], mix_edge.inputs['Factor'])
    nt.links.new(mix_suture.outputs['Result'], mix_edge.inputs['A'])

    nt.links.new(mix_edge.outputs['Result'], bsdf.inputs['Base Color'])

    # Dramatic Roughness Breakup:
    #   - Polished worn bone crests (`Bone_Wear.R`) -> 0.34
    #   - Smooth weathered cortical bone -> 0.56
    #   - Porous spongy bone (`Bone_Patina.B`), cracks, moss -> 0.94
    r_base = nt.nodes.new('ShaderNodeMapRange')
    r_base.inputs['From Min'].default_value = 0.15
    r_base.inputs['From Max'].default_value = 0.85
    r_base.inputs['To Min'].default_value = 0.72
    r_base.inputs['To Max'].default_value = 0.44
    nt.links.new(noise_med.outputs['Fac'], r_base.inputs['Value'])

    # Reduce roughness on convex worn ridges
    r_wear_sub = nt.nodes.new('ShaderNodeMath')
    r_wear_sub.operation = 'MULTIPLY'
    r_wear_sub.inputs[1].default_value = 0.16
    nt.links.new(sep_wear.outputs['Red'], r_wear_sub.inputs[0])

    r_after_wear = nt.nodes.new('ShaderNodeMath')
    r_after_wear.operation = 'SUBTRACT'
    nt.links.new(r_base.outputs['Result'], r_after_wear.inputs[0])
    nt.links.new(r_wear_sub.outputs[0], r_after_wear.inputs[1])

    # Increase roughness in cavities & porous areas
    r_dirty_add = nt.nodes.new('ShaderNodeMath')
    r_dirty_add.operation = 'MAXIMUM'
    nt.links.new(sep_wear.outputs['Green'], r_dirty_add.inputs[0])
    nt.links.new(sep_pat.outputs['Blue'], r_dirty_add.inputs[1])

    r_dirty_w = nt.nodes.new('ShaderNodeMath')
    r_dirty_w.operation = 'MULTIPLY'
    r_dirty_w.inputs[1].default_value = 0.38
    nt.links.new(r_dirty_add.outputs[0], r_dirty_w.inputs[0])

    r_final = nt.nodes.new('ShaderNodeMath')
    r_final.operation = 'ADD'
    r_final.use_clamp = True
    nt.links.new(r_after_wear.outputs[0], r_final.inputs[0])
    nt.links.new(r_dirty_w.outputs[0], r_final.inputs[1])

    r_clamp = nt.nodes.new('ShaderNodeMapRange')
    r_clamp.inputs['From Min'].default_value = 0.0
    r_clamp.inputs['From Max'].default_value = 1.0
    r_clamp.inputs['To Min'].default_value = 0.32
    r_clamp.inputs['To Max'].default_value = 0.94
    nt.links.new(r_final.outputs[0], r_clamp.inputs['Value'])
    nt.links.new(r_clamp.outputs['Result'], bsdf.inputs['Roughness'])

    if 'Subsurface Weight' in bsdf.inputs:
        bsdf.inputs['Subsurface Weight'].default_value = 0.025
    if 'Specular IOR Level' in bsdf.inputs:
        bsdf.inputs['Specular IOR Level'].default_value = 0.45

    # Multi-scale Procedural Bump: medium stone-bone relief + Haversian bone striations + spongy pores!
    b_mix1 = nt.nodes.new('ShaderNodeMath')
    b_mix1.operation = 'MULTIPLY_ADD'
    b_mix1.inputs[1].default_value = 0.48
    nt.links.new(noise_med.outputs['Fac'], b_mix1.inputs[0])
    nt.links.new(noise_grain.outputs['Fac'], b_mix1.inputs[2])

    # Modulate Voronoi micro-pores by `Bone_Patina.B` (porous regions get deep bone pitting!)
    pore_inv = nt.nodes.new('ShaderNodeMath')
    pore_inv.operation = 'SUBTRACT'
    pore_inv.inputs[0].default_value = 1.0
    nt.links.new(ramp_pores.outputs['Color'], pore_inv.inputs[1])

    pore_mod = nt.nodes.new('ShaderNodeMath')
    pore_mod.operation = 'MULTIPLY'
    nt.links.new(pore_inv.outputs[0], pore_mod.inputs[0])
    nt.links.new(sep_pat.outputs['Blue'], pore_mod.inputs[1])

    b_total = nt.nodes.new('ShaderNodeMath')
    b_total.operation = 'MULTIPLY_ADD'
    b_total.inputs[1].default_value = -0.65
    nt.links.new(pore_mod.outputs[0], b_total.inputs[0])
    nt.links.new(b_mix1.outputs[0], b_total.inputs[2])

    bump = nt.nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = 0.30
    bump.inputs['Distance'].default_value = 0.010
    nt.links.new(b_total.outputs[0], bump.inputs['Height'])
    nt.links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])
    mats['bone'] = mat_bone

    # --------------------------------------------------------------------------
    # 2) Ancient Enamel Teeth & Fangs Material (Root-to-Tip Gradient + Enamel Craze!)
    # --------------------------------------------------------------------------
    mat_teeth = bpy.data.materials.new(f"{prefix}_CinemaTeeth_Mat")
    nt_t = mat_teeth.node_tree
    nt_t.nodes.clear()
    out_t = nt_t.nodes.new('ShaderNodeOutputMaterial')
    bsdf_t = nt_t.nodes.new('ShaderNodeBsdfPrincipled')
    nt_t.links.new(bsdf_t.outputs[0], out_t.inputs[0])

    attr_tw = nt_t.nodes.new('ShaderNodeAttribute')
    attr_tw.attribute_name = "Bone_Patina"
    sep_tw = nt_t.nodes.new('ShaderNodeSeparateColor')
    nt_t.links.new(attr_tw.outputs['Color'], sep_tw.inputs['Color'])
    # Green = root(0.0) -> crown tip(1.0) baked per-tooth gradient!

    ao_t = nt_t.nodes.new('ShaderNodeAmbientOcclusion')
    ao_t.samples = 16
    ao_t.only_local = True
    ao_t.inputs['Distance'].default_value = 0.14

    tc_t = nt_t.nodes.new('ShaderNodeTexCoord')
    map_t = nt_t.nodes.new('ShaderNodeMapping')
    map_t.inputs['Scale'].default_value = (4.5, 4.5, 0.6)  # Vertical enamel stress striations!
    nt_t.links.new(tc_t.outputs['Object'], map_t.inputs['Vector'])

    n_t = nt_t.nodes.new('ShaderNodeTexNoise')
    n_t.inputs['Scale'].default_value = 16.0
    n_t.inputs['Detail'].default_value = 8.0
    n_t.inputs['Roughness'].default_value = 0.62
    nt_t.links.new(map_t.outputs['Vector'], n_t.inputs['Vector'])

    # Combine root->tip gradient with local AO so tooth sockets are deeply stained!
    grad_ao = nt_t.nodes.new('ShaderNodeMath')
    grad_ao.operation = 'MULTIPLY'
    nt_t.links.new(sep_tw.outputs['Green'], grad_ao.inputs[0])
    nt_t.links.new(ao_t.outputs['AO'], grad_ao.inputs[1])

    ramp_t = nt_t.nodes.new('ShaderNodeValToRGB')
    ramp_t.color_ramp.elements[0].position = 0.06
    ramp_t.color_ramp.elements[0].color = hex_rgba("#242012")  # Warm dark ancient gumline calculus
    et1 = ramp_t.color_ramp.elements.new(0.28)
    et1.color = hex_rgba("#7A734B")                             # Aged weathered dentin neck
    et2 = ramp_t.color_ramp.elements.new(0.64)
    et2.color = hex_rgba("#C4BF92")                             # Classic Terraria olive-ivory tooth
    ramp_t.color_ramp.elements[3].position = 0.92
    ramp_t.color_ramp.elements[3].color = hex_rgba("#E4E0BD")   # Worn biting enamel tip
    nt_t.links.new(grad_ao.outputs[0], ramp_t.inputs['Fac'])

    mix_tn = nt_t.nodes.new('ShaderNodeMix')
    mix_tn.data_type = 'RGBA'
    mix_tn.inputs['Factor'].default_value = 0.16
    mix_tn.inputs['B'].default_value = hex_rgba("#4A482F")
    nt_t.links.new(ramp_t.outputs['Color'], mix_tn.inputs['A'])
    nt_t.links.new(mix_tn.outputs['Result'], bsdf_t.inputs['Base Color'])

    # Roughness: dirty matte root (0.82) -> slightly lustrous worn enamel crown (0.28)
    map_tr = nt_t.nodes.new('ShaderNodeMapRange')
    map_tr.inputs['From Min'].default_value = 0.10
    map_tr.inputs['From Max'].default_value = 0.88
    map_tr.inputs['To Min'].default_value = 0.82
    map_tr.inputs['To Max'].default_value = 0.28
    nt_t.links.new(sep_tw.outputs['Green'], map_tr.inputs['Value'])
    nt_t.links.new(map_tr.outputs['Result'], bsdf_t.inputs['Roughness'])

    if 'Coat Weight' in bsdf_t.inputs:
        bsdf_t.inputs['Coat Weight'].default_value = 0.18
    if 'Coat Roughness' in bsdf_t.inputs:
        bsdf_t.inputs['Coat Roughness'].default_value = 0.22
    if 'Subsurface Weight' in bsdf_t.inputs:
        bsdf_t.inputs['Subsurface Weight'].default_value = 0.04

    bump_t = nt_t.nodes.new('ShaderNodeBump')
    bump_t.inputs['Strength'].default_value = 0.14
    bump_t.inputs['Distance'].default_value = 0.004
    nt_t.links.new(n_t.outputs['Fac'], bump_t.inputs['Height'])
    nt_t.links.new(bump_t.outputs['Normal'], bsdf_t.inputs['Normal'])
    mats['teeth'] = mat_teeth

    # --------------------------------------------------------------------------
    # 3) Deep Abyssal Cranial Void Backing (Zero Specular Light-Absorbing Interior)
    # --------------------------------------------------------------------------
    mat_void = bpy.data.materials.new(f"{prefix}_CavityVoid_Mat")
    bsdf_v = get_bsdf(mat_void.node_tree)
    bsdf_v.inputs['Base Color'].default_value = (0.0015, 0.0018, 0.0028, 1.0)
    bsdf_v.inputs['Roughness'].default_value = 1.0
    if 'Specular IOR Level' in bsdf_v.inputs:
        bsdf_v.inputs['Specular IOR Level'].default_value = 0.0
    mats['void'] = mat_void

    return mats


# ==============================================================================
# 2. TRUE DUAL-PIECE ANATOMICAL SKULL (CRANIUM + SEPARATE U-SHAPED MANDIBLE!)
# ==============================================================================

def _load_sprite_half_profile(png_path, scale=0.020):
    im = bpy.data.images.load(png_path)
    w, h = im.size
    px = np.array(im.pixels[:], dtype=np.float32).reshape((h, w, 4))
    alpha = px[:, :, 3] > 0.5
    bpy.data.images.remove(im)

    alpha_sym = alpha | alpha[:, ::-1]
    zs, hws = [], []
    cx = (w - 1) * 0.5
    cz = (h - 1) * 0.5
    for r in range(h):
        cols = np.where(alpha_sym[r])[0]
        if len(cols) == 0:
            continue
        zs.append((r - cz) * scale)
        hws.append((cols.max() - cx + 0.5) * scale)

    zs = np.array(zs, dtype=np.float64)
    hws = np.array(hws, dtype=np.float64)
    for _ in range(6):
        hn = hws.copy()
        hn[1:-1] = 0.25 * hws[:-2] + 0.50 * hws[1:-1] + 0.25 * hws[2:]
        hws = hn
    return zs, hws


def _sculpt_cranium_micro_details_v5(mesh):
    """
    Apply ultra-refined 3D osteological sculpting onto the high-density Cranium (~130k verts):
      - Angry overhanging brow ridge refinement + supraorbital notches + twin glabella frown creases
      - Beveled infraorbital rim + infraorbital foramina + chiseled nasal bridge
      - Scalloped maxillary alveolar root ridges (hugging every single upper tooth!)
      - Sweeping Superior Temporal Line separating cranium dome from recessed temporal fossa
      - REAL 3D Zigzag Cranial Sutures (Coronal, Sagittal, Lambdoid, Squamous, Zygomaticofrontal!)
      - Branching ancient battle fracture across right forehead + secondary temple crack + brow & zygomatic nicks
      - Superior Nuchal Line & External Occipital Protuberance on back of cranium
      - Localized bone porosity & organic cortical relief
    Returns (suture_crack_mask, porous_mask) for Vertex Attribute baking!
    """
    n = len(mesh.vertices)
    co = np.empty(n * 3, dtype=np.float64)
    no = np.empty(n * 3, dtype=np.float64)
    mesh.vertices.foreach_get("co", co)
    mesh.vertices.foreach_get("normal", no)
    pts = co.reshape((n, 3))
    nrms = no.reshape((n, 3))

    x, y, z = pts[:, 0], pts[:, 1], pts[:, 2]
    ax = np.abs(x)
    front_m = np_smoothstep(-0.18, -0.44, y)
    back_m = np_smoothstep(0.18, 0.48, y)

    # Protect deep inside eye/nose/palate sockets so smooth beveled walls stay clean!
    inside_eye = (np_smoothstep(-0.42, -0.22, y) * np_smoothstep(0.06, 0.44, z)
                  * np_smoothstep(0.11, 0.19, ax) * (1.0 - np_smoothstep(0.54, 0.62, ax)))
    inside_nose = (np_smoothstep(-0.44, -0.24, y) * np_smoothstep(-0.22, 0.08, z)
                   * (1.0 - np_smoothstep(0.09, 0.15, ax)))
    socket_shield = 1.0 - 0.88 * np.clip(inside_eye + inside_nose, 0.0, 1.0)

    disp = np.zeros(n, dtype=np.float64)
    crevice_feat = np.zeros(n, dtype=np.float64)

    # 1) Sculpted Chiseled Angry V-Brow + Glabella Frown Furrows + Supraorbital Notches
    brow_z = 0.255 + 0.46 * ax
    brow_shelf = (np.exp(-((z - brow_z) / 0.058) ** 2)
                  * (1.0 - np_smoothstep(0.55, 0.69, ax))
                  * front_m * np_smoothstep(0.35, 0.75, -nrms[:, 1]))
    disp += brow_shelf * 0.024

    # Twin deep glabella frown creases right above inner eye corners
    frown = (np.exp(-((ax - 0.065) / 0.019) ** 2)
             * np.exp(-((z - 0.29) / 0.095) ** 2) * front_m)
    disp -= frown * 0.022
    crevice_feat = np.maximum(crevice_feat, frown * 0.65)

    # Twin Supraorbital Notches (authentic anatomical indent on upper-inner orbital rim!)
    so_notch = np.exp(-(((ax - 0.21) / 0.022) ** 2 + ((z - 0.345) / 0.022) ** 2)) * front_m
    disp -= so_notch * 0.016
    crevice_feat = np.maximum(crevice_feat, so_notch * 0.75)

    # Crisp Infraorbital Rim + Infraorbital Foramina (small anatomical nerve holes below eyes!)
    inf_rim_z = 0.03 + 0.13 * np_smoothstep(0.18, 0.58, ax)
    inf_rim = (np.exp(-((z - inf_rim_z) / 0.034) ** 2)
               * np_smoothstep(0.14, 0.22, ax) * (1.0 - np_smoothstep(0.56, 0.68, ax))
               * front_m)
    disp += inf_rim * 0.018

    io_foramen = np.exp(-(((ax - 0.27) / 0.022) ** 2 + ((z + 0.065) / 0.019) ** 2)) * front_m
    disp -= io_foramen * 0.024
    crevice_feat = np.maximum(crevice_feat, io_foramen * 0.95)

    # Chiseled Nasal Bridge Ridge
    nasal_ridge = np.exp(-(ax / 0.055) ** 2) * np.exp(-((z - 0.13) / 0.10) ** 2) * front_m
    disp += nasal_ridge * 0.022

    # 2) Scalloped Maxillary Alveolar Root Ridges (hugging every upper tooth!)
    upper_tooth_xs = [-0.390, -0.322, -0.205, -0.072, 0.072, 0.205, 0.322, 0.390]
    upper_alv = np.zeros(n, dtype=np.float64)
    upper_alv_valleys = np.zeros(n, dtype=np.float64)
    for tx in upper_tooth_xs:
        is_canine = abs(abs(tx) - 0.205) < 0.02
        w = 0.040 if is_canine else 0.032
        amp = 0.028 if is_canine else 0.017
        h_z = 0.088 if is_canine else 0.062
        upper_alv += amp * np.exp(-((x - tx) / w) ** 2) * np.exp(-((z + 0.295) / h_z) ** 2)
    # Dark interdental bone valleys between tooth roots
    valley_xs = [-0.265, -0.138, 0.0, 0.138, 0.265]
    for vx in valley_xs:
        upper_alv_valleys += np.exp(-((x - vx) / 0.016) ** 2) * np.exp(-((z + 0.31) / 0.055) ** 2)
    alv_mask = np_smoothstep(-0.20, -0.38, y) * (1.0 - np_smoothstep(-0.37, -0.42, z))
    disp += (upper_alv - 0.011 * upper_alv_valleys) * alv_mask
    crevice_feat = np.maximum(crevice_feat, np.clip(upper_alv_valleys * alv_mask * 0.60, 0.0, 1.0))

    # 3) Sweeping Superior Temporal Line & Occipital Nuchal Crest (3/4, Side & Back anatomical hero details!)
    temp_line_z = 0.46 - 0.28 * np_smoothstep(-0.34, 0.56, y)
    temp_line = (np.exp(-((z - temp_line_z) / 0.042) ** 2)
                 * np_smoothstep(0.36, 0.54, ax)
                 * np_smoothstep(-0.46, -0.18, y) * (1.0 - np_smoothstep(0.42, 0.66, y)))
    disp += temp_line * 0.018

    # Superior Nuchal Line + External Occipital Protuberance on back of cranium!
    nuchal_z = 0.04 - 0.10 * np_smoothstep(0.0, 0.52, ax)
    nuchal_ridge = np.exp(-((z - nuchal_z) / 0.045) ** 2) * (1.0 - np_smoothstep(0.44, 0.60, ax)) * back_m
    occ_prot = np.exp(-((ax / 0.095) ** 2 + ((z - 0.05) / 0.055) ** 2)) * back_m
    disp += nuchal_ridge * 0.018 + occ_prot * 0.022

    # 4) REAL 3D FINE OSTEOLOGICAL ZIGZAG CRANIAL SUTURES (Coronal, Sagittal, Lambdoid, Squamous, Zygomaticofrontal!)
    # Coronal suture (fine realistic zigzag cranial seam across top of skull behind forehead)
    zig_cor = 0.012 * np.sin(x * 46.0) + 0.006 * np.sin(x * 98.0 + 0.9) + 0.003 * np.sin(x * 165.0)
    cor_dist = y - (-0.04 + 0.14 * ax * ax) + zig_cor
    s_coronal = np.exp(-(cor_dist / 0.0072) ** 2) * np_smoothstep(0.24, 0.44, z)

    # Sagittal suture (fine interlocking seam down center crown)
    zig_sag = 0.011 * np.sin(y * 50.0) + 0.005 * np.sin(y * 108.0 + 1.4)
    s_sagittal = (np.exp(-((x + zig_sag) / 0.0068) ** 2)
                  * np_smoothstep(-0.04, 0.05, y) * (1.0 - np_smoothstep(0.56, 0.68, y))
                  * np_smoothstep(0.45, 0.65, z))

    # Lambdoid suture (inverted-V seam across back of skull!)
    zig_lam = 0.012 * np.sin(x * 44.0) + 0.005 * np.sin(x * 96.0)
    lam_z = 0.48 - 0.62 * ax + zig_lam
    s_lambdoid = (np.exp(-((z - lam_z) / 0.0072) ** 2)
                  * back_m * np_smoothstep(0.26, 0.48, y)
                  * (1.0 - np_smoothstep(0.52, 0.64, ax)))

    # Squamous suture (curved arc above each ear/temporal fossa!)
    sq_z = 0.25 - 0.34 * ((y - 0.08) / 0.36) ** 2 + 0.007 * np.sin(y * 54.0)
    s_squamous = (np.exp(-((z - sq_z) / 0.0068) ** 2)
                  * np_smoothstep(0.42, 0.56, ax)
                  * np_smoothstep(-0.24, -0.12, y) * (1.0 - np_smoothstep(0.32, 0.44, y)))

    # Zygomaticofrontal suture (crisp fine horizontal bone seam at outer upper orbital pillar!)
    s_zf = (np.exp(-((z - 0.36 + 0.005 * np.sin(y * 65.0)) / 0.0060) ** 2)
            * np_smoothstep(0.52, 0.60, ax) * np_smoothstep(-0.46, -0.34, y) * (1.0 - np_smoothstep(-0.20, -0.12, y)))

    sutures = np.clip(s_coronal + s_sagittal + s_lambdoid + s_squamous + s_zf, 0.0, 1.0)
    disp -= sutures * 0.0075
    crevice_feat = np.maximum(crevice_feat, sutures * 0.72)

    # 5) Epic Ancient Dungeon-Boss Battle Scars, Branching Fractures & Chipped Nicks!
    # Main jagged branching forehead fracture (right brow -> upper crown)
    c1_path = (x - 0.31) + 0.44 * (z - 0.45) + 0.018 * np.sin(z * 28.0) + 0.007 * np.sin(z * 72.0)
    c1_main = (np.exp(-(c1_path / 0.0075) ** 2)
               * np_smoothstep(0.40, 0.46, z) * (1.0 - np_smoothstep(0.84, 0.92, z)) * front_m)
    # Branching hairline split off main fracture!
    c1_branch_path = (x - 0.23) - 0.65 * (z - 0.64) + 0.010 * np.sin(z * 42.0)
    c1_branch = (np.exp(-(c1_branch_path / 0.0058) ** 2)
                 * np_smoothstep(0.62, 0.66, z) * (1.0 - np_smoothstep(0.82, 0.88, z)) * front_m)

    # Secondary left temporal-frontal crack
    c2_path = (x + 0.42) - 0.50 * (z - 0.50) + 0.014 * np.sin(z * 38.0)
    c2_mask = (np.exp(-(c2_path / 0.0065) ** 2)
               * np_smoothstep(0.44, 0.51, z) * (1.0 - np_smoothstep(0.75, 0.83, z)) * front_m)

    # Subtle occipital battle fracture on back-left cranium (rewards turntable/back views!)
    c3_path = (x + 0.18) + 0.50 * (z - 0.16) + 0.014 * np.sin(z * 34.0)
    c3_mask = (np.exp(-(c3_path / 0.0068) ** 2)
               * np_smoothstep(0.06, 0.14, z) * (1.0 - np_smoothstep(0.44, 0.52, z)) * back_m)

    # Chipped battle notch on left angry brow + right cheekbone edge
    brow_nick = np.exp(-(((x + 0.25) / 0.032) ** 2 + ((z - 0.36) / 0.020) ** 2)) * front_m
    cheek_nick = np.exp(-(((x - 0.54) / 0.034) ** 2 + ((z + 0.01) / 0.024) ** 2)) * np_smoothstep(-0.48, -0.25, y)

    cracks = np.clip(c1_main + 0.72 * c1_branch + 0.80 * c2_mask + 0.72 * c3_mask, 0.0, 1.0)
    # Slight raised bone lip immediately flanking main cracks for sharp raking-light catch!
    crack_lip = (np.exp(-((np.abs(c1_path) - 0.015) / 0.009) ** 2)
                 * np_smoothstep(0.42, 0.48, z) * (1.0 - np_smoothstep(0.82, 0.90, z)) * front_m)
    disp += crack_lip * 0.0035
    disp -= cracks * 0.016 + brow_nick * 0.018 + cheek_nick * 0.015
    crevice_feat = np.maximum(crevice_feat, np.clip(cracks * 0.92 + brow_nick * 0.65 + cheek_nick * 0.60, 0.0, 1.0))

    # 6) Organic Chiseled Cortical Surface Relief + Localized Weathered Bone Pitting
    broad_chisel = np_fbm3(x * 3.6 + 1.2, y * 3.6 - 0.5, z * 3.6 + 0.9, octaves=3) * 0.0085
    porous_noise = np.clip(np_fbm3(x * 5.2 - 0.8, y * 5.2 + 1.4, z * 5.2, octaves=3) * 0.5 + 0.5, 0.0, 1.0)
    # Concentrate spongy weathered bone pitting on temporal fossae, mastoids, brow crevices & fractures!
    porous_zone = np.clip(
        0.22 + 0.45 * np_smoothstep(0.46, 0.74, porous_noise)
        + 0.40 * (1.0 - np_smoothstep(-0.08, 0.25, z))
        + 0.50 * cracks,
        0.0, 1.0
    )
    fine_pits = np.clip(np_ridged3(x * 13.5, y * 13.5, z * 13.5, octaves=2) - 0.46, 0.0, 1.0) * -0.0085 * porous_zone

    total_disp = (disp + broad_chisel + fine_pits) * socket_shield
    pts += nrms * total_disp[:, None]

    mesh.vertices.foreach_set("co", pts.ravel())
    mesh.update()
    return crevice_feat * socket_shield, porous_zone


def _sculpt_mandible_micro_details_v5(mesh):
    """
    Apply realistic osteological relief onto the independent U-shaped Mandible (~35k verts):
      - Scalloped lower alveolar tooth root ridges + mental protuberance & twin tubercles
      - Twin carved Mental Foramina (anatomical chin nerve openings!)
      - Crisp Oblique Line & Masseteric Tuberosity roughness on gonial angles
      - Subtle old battle hairline crack along left chin/body + natural weathered bone relief
    """
    n = len(mesh.vertices)
    co = np.empty(n * 3, dtype=np.float64)
    no = np.empty(n * 3, dtype=np.float64)
    mesh.vertices.foreach_get("co", co)
    mesh.vertices.foreach_get("normal", no)
    pts = co.reshape((n, 3))
    nrms = no.reshape((n, 3))

    x, y, z = pts[:, 0], pts[:, 1], pts[:, 2]
    ax = np.abs(x)
    front_m = np_smoothstep(-0.22, -0.45, y)
    outer_m = np_smoothstep(0.15, 0.55, np.sign(x) * nrms[:, 0] + np.maximum(0.0, -nrms[:, 1]))

    disp = np.zeros(n, dtype=np.float64)
    crevice_feat = np.zeros(n, dtype=np.float64)

    # 1) Lower Alveolar Tooth Root Ridges
    lower_tooth_xs = [-0.348, -0.268, -0.162, -0.058, 0.058, 0.162, 0.268, 0.348]
    alv = np.zeros(n, dtype=np.float64)
    for tx in lower_tooth_xs:
        is_fang = abs(abs(tx) - 0.268) < 0.02
        amp = 0.020 if is_fang else 0.013
        alv += amp * np.exp(-((x - tx) / 0.032) ** 2)
    alv *= np.exp(-((z + 0.72) / 0.052) ** 2) * outer_m
    disp += alv

    # 2) Strong Mental Protuberance (Chin Boss), Twin Mental Tubercles & Subtle Mental Cleft
    chin_boss = np.exp(-((ax - 0.105) / 0.095) ** 2) * np.exp(-((z + 0.90) / 0.070) ** 2) * front_m
    chin_cleft = np.exp(-(ax / 0.032) ** 2) * np.exp(-((z + 0.90) / 0.048) ** 2) * front_m
    disp += chin_boss * 0.018 - chin_cleft * 0.012
    crevice_feat = np.maximum(crevice_feat, chin_cleft * 0.45)

    # 3) Twin Carved Mental Foramina (classic skull anatomical landmark on lower jaw!)
    m_foramen = np.exp(-(((ax - 0.235) / 0.021) ** 2 + ((z + 0.815) / 0.018) ** 2)) * front_m
    disp -= m_foramen * 0.022
    crevice_feat = np.maximum(crevice_feat, m_foramen * 0.95)

    # 4) Oblique Line & Gonial Masseteric Tuberosity Ridges
    oblique_z = -0.84 + 0.26 * np_smoothstep(0.24, 0.46, ax)
    oblique = np.exp(-((z - oblique_z) / 0.036) ** 2) * np_smoothstep(0.26, 0.40, ax) * outer_m
    masseter_pit = np.exp(-(((ax - 0.45) / 0.07) ** 2 + ((y + 0.08) / 0.11) ** 2 + ((z + 0.46) / 0.12) ** 2)) * outer_m
    disp += oblique * 0.015 - masseter_pit * 0.016

    # 5) Subtle Ancient Chin Fracture (asymmetric storytelling!)
    j_crack_p = (x + 0.14) - 0.35 * (z + 0.88) + 0.010 * np.sin(z * 42.0)
    j_crack = (np.exp(-(j_crack_p / 0.008) ** 2)
               * np_smoothstep(-0.96, -0.90, z) * (1.0 - np_smoothstep(-0.74, -0.69, z)) * front_m)
    disp -= j_crack * 0.016
    crevice_feat = np.maximum(crevice_feat, j_crack * 0.92)

    # 6) Subtle Organic Weathering (keep condyles smooth!)
    condyle_shield = 1.0 - 0.85 * np_smoothstep(-0.24, -0.15, z)
    broad = np_fbm3(x * 4.2 + 2.1, y * 4.2, z * 4.2 - 1.3, octaves=3) * 0.0065
    porous_zone = np.clip(0.25 + 0.45 * np_smoothstep(0.32, 0.48, ax) + 0.45 * j_crack, 0.0, 1.0)
    pits = np.clip(np_ridged3(x * 14.0, y * 14.0, z * 14.0, octaves=2) - 0.48, 0.0, 1.0) * -0.0065 * porous_zone

    pts += nrms * ((disp + broad + pits) * condyle_shield)[:, None]
    mesh.vertices.foreach_set("co", pts.ravel())
    mesh.update()
    return crevice_feat, porous_zone


def build_cinema_cranium_v5(prefix="Skeletron"):
    """
    Build the TRUE Independent Anatomical Skeletron Cranium (Upper Skull):
      - Sprite-locked iconic front dome, angry brow, wide zygomatic cheekbones & tapered maxilla
      - Genuine recessed Temporal Fossae + TRUE DETACHED OPEN 3D ZYGOMATIC ARCHES (daylight tunnel!)
      - Authentic Occipital base, Mastoid Processes, Ear Canals, TMJ Fossae, Foramen Magnum & Concave Hard Palate!
      - Smooth 64-seg beveled eye & nasal carvers -> ZERO jagged rims!
      - Recessed Vomer septum + twin curved Nasal Conchae + sharp Anterior Nasal Spine!
    """
    head_png = os.path.join(SPRITES_DIR, "Skeletron_Head.png")
    zs_sp, hws_sp = _load_sprite_half_profile(head_png, scale=0.020)

    # --- 1) BUILD ANATOMICAL NEUROCRANIUM + UPPER FACIAL MASK (z from -0.37 up to +1.02) ---
    bm = bmesh.new()
    n_theta = 72
    z_min_cr = -0.36
    z_max_cr = float(zs_sp[-1]) - 0.004
    z_samples = np.linspace(z_min_cr, z_max_cr, 78)

    v_bot = bm.verts.new((0.0, -0.26, z_min_cr - 0.005))
    v_top = bm.verts.new((0.0,  0.08, float(zs_sp[-1])))
    rings = []

    for z_f in z_samples:
        # Reference sprite half-width for upper dome & cheekbones
        hw_sprite = float(np.interp(z_f, zs_sp, hws_sp))
        # Upper cranium (z > 0.05) follows sprite dome; below z=0.05 tapers cleanly into Maxilla (`hw ~ 0.45`)!
        maxilla_m = 1.0 - float(np_smoothstep(-0.18, 0.08, z_f))
        hw_f = hw_sprite * (1.0 - maxilla_m) + min(hw_sprite, 0.46) * maxilla_m
        hw_f = max(hw_f, 0.03)

        # True anatomical front-to-back cranial depth (NO cylinder drop at back!)
        dome_top = math.sqrt(max(0.03, 1.0 - max(0.0, (z_f - 0.36) / 0.68) ** 2))
        # Back of cranium curves gracefully inward underneath the occipital bone (`z < 0.08`)!
        occ_under = float(np_smoothstep(-0.22, 0.14, z_f))
        y_front = -(0.54 + 0.08 * float(np_smoothstep(-0.25, 0.25, z_f))) * dome_top
        # Maxilla juts slightly forward at upper tooth arch (`z ~ -0.32`), cheekbones flare out at `z ~ 0.0`
        y_back = (0.76 * occ_under + 0.02 * (1.0 - occ_under)) * dome_top
        y_mid = -0.22 * (1.0 - occ_under) + 0.08 * occ_under

        ring = []
        for k in range(n_theta):
            th = 2.0 * math.pi * k / n_theta
            ct = math.cos(th)
            st = math.sin(th)

            # Base X width
            px = ct * hw_f

            if st < 0.0:
                py = y_mid + ((-st) ** 0.86) * (y_front - y_mid)
                ax = abs(px)
                # Controlled menacing overhanging V-brow (sculpted shelf, NOT a swollen sausage!)
                brow_z = 0.26 + 0.46 * ax
                brow_r = math.exp(-((z_f - brow_z) / 0.092) ** 2) * (1.0 - float(np_smoothstep(0.54, 0.72, ax)))
                # Strong sculpted cheekbones flaring forward-outward (iconic Terraria face!)
                cheek_r = math.exp(-((ax - 0.56) / 0.16) ** 2) * math.exp(-((z_f + 0.02) / 0.15) ** 2)
                # Crisp nasal bridge
                nose_r = math.exp(-(ax / 0.09) ** 2) * math.exp(-((z_f - 0.10) / 0.13) ** 2)
                # Slight forward prominence of maxillary dental arch (`z ~ -0.30`)
                max_arch = math.exp(-((z_f + 0.30) / 0.11) ** 2) * math.exp(-(ax / 0.36) ** 2)
                py -= (brow_r * 0.072 + cheek_r * 0.068 + nose_r * 0.065 + max_arch * 0.055) * (-st)
            else:
                py = y_mid + (st ** 0.88) * (y_back - y_mid)
                # Authentic anatomical occipital curve + subtle parietal bosses
                occ_bulge = math.exp(-((z_f - 0.18) / 0.28) ** 2) * (st ** 1.8) * occ_under
                par_boss = math.exp(-((z_f - 0.42) / 0.22) ** 2) * (abs(ct) ** 2) * (st ** 0.8) * occ_under
                py += occ_bulge * 0.075
                px += math.copysign(par_boss * 0.032, px)

            # --- CRITICAL ANATOMICAL SCULPT: DEEP RECESSED TEMPORAL FOSSA! ---
            # Pinch the side wall of the neurocranium INWARD behind the orbital pillar (`y in [-0.26, +0.34]`)
            # so the detached 3D Zygomatic Arch bridges across REAL OPEN EMPTY AIR!
            tf_y = float(np_smoothstep(-0.34, -0.14, py)) * (1.0 - float(np_smoothstep(0.24, 0.44, py)))
            tf_z = float(np_smoothstep(-0.24, -0.06, z_f)) * (1.0 - float(np_smoothstep(0.32, 0.48, z_f)))
            tf_side = abs(ct) ** 1.6
            pinch = tf_y * tf_z * tf_side * 0.185
            if abs(px) > 0.05:
                px -= math.copysign(pinch, px)

            # Sculpt crisp sub-zygomatic maxilla cheek taper (`z < -0.12`, `y < -0.15`) so cheekbones pop!
            sub_z = (1.0 - float(np_smoothstep(-0.26, -0.04, z_f))) * float(np_smoothstep(-0.08, -0.32, py))
            if abs(px) > 0.38 and sub_z > 0.01:
                px = math.copysign(0.38 + (abs(px) - 0.38) * (1.0 - 0.42 * sub_z), px)

            ring.append(bm.verts.new((px, py, float(z_f))))
        rings.append(ring)

    for i in range(len(rings) - 1):
        for k in range(n_theta):
            k2 = (k + 1) % n_theta
            bm.faces.new((rings[i][k], rings[i][k2], rings[i + 1][k2], rings[i + 1][k]))
    for k in range(n_theta):
        k2 = (k + 1) % n_theta
        bm.faces.new((v_bot, rings[0][k2], rings[0][k]))
        bm.faces.new((v_top, rings[-1][k], rings[-1][k2]))

    # --- 1B) SEAMLESS SCULPTED ZYGOMATIC ARCHES, CHEEKBONES, TAPERED MASTOIDS & MAXILLARY HORSESHOE! ---
    for s in (-1.0, 1.0):
        # Sleek sculpted Malar/Zygomatic Cheekbone (tucked flush into cheek contour — ZERO protruding hamster ball!)
        _add_ellipsoid(bm, (s * 0.555, -0.355, -0.015), (0.115, 0.125, 0.115), subdiv=3, rot_deg=(0, s * -16, s * 18))

        # Seamless Lateral Orbital Pillar sweeping smoothly INTO the brow ridge (ZERO glued-on tube endcap!)
        pillar_pts = [
            (Vector((s * 0.565, -0.345, -0.04)), 0.056, 0.068),
            (Vector((s * 0.595, -0.345,  0.14)), 0.054, 0.068),
            (Vector((s * 0.565, -0.355,  0.34)), 0.056, 0.072),
            (Vector((s * 0.460, -0.355,  0.48)), 0.062, 0.078),
        ]
        _add_tube_spline(bm, pillar_pts, n_ring=14, ref_up=(0, 1, 0))

        # TRUE DETACHED OPEN 3D ZYGOMATIC ARCH sweeping gracefully from malar cheekbone to temporal root!
        arch_pts = [
            (Vector((s * 0.555, -0.33, -0.03)), 0.042, 0.072),
            (Vector((s * 0.675, -0.15, -0.01)), 0.032, 0.056),
            (Vector((s * 0.695,  0.04,  0.00)), 0.030, 0.050),
            (Vector((s * 0.645,  0.22,  0.02)), 0.034, 0.050),
            (Vector((s * 0.525,  0.35,  0.04)), 0.046, 0.062),
        ]
        _add_tube_spline(bm, arch_pts, n_ring=14, sq_exp=0.72)

        # Organically Tapered Conical Mastoid Process growing seamlessly OUT of temporal/occipital skull base!
        mastoid_pts = [
            (Vector((s * 0.465, 0.25,  0.02)), 0.088, 0.110),
            (Vector((s * 0.455, 0.23, -0.10)), 0.072, 0.088),
            (Vector((s * 0.425, 0.20, -0.21)), 0.045, 0.054),
        ]
        _add_tube_spline(bm, mastoid_pts, n_ring=14, ref_up=(0, 1, 0))
        # Subtle Occipital Condyle flanking Foramen Magnum at skull base
        _add_ellipsoid(bm, (s * 0.16, 0.22, -0.17), (0.062, 0.095, 0.052), subdiv=2)

    # Solid U-Shaped Maxillary Alveolar Horseshoe (thick crisp upper dental arch!)
    max_arch_pts = [
        (Vector((-0.41, -0.02, -0.31)), 0.082, 0.105),
        (Vector((-0.42, -0.18, -0.31)), 0.085, 0.105),
        (Vector((-0.37, -0.33, -0.31)), 0.088, 0.102),
        (Vector((-0.24, -0.45, -0.30)), 0.092, 0.100),
        (Vector(( 0.00, -0.50, -0.29)), 0.095, 0.100),
        (Vector(( 0.24, -0.45, -0.30)), 0.092, 0.100),
        (Vector(( 0.37, -0.33, -0.31)), 0.088, 0.102),
        (Vector(( 0.42, -0.18, -0.31)), 0.085, 0.105),
        (Vector(( 0.41, -0.02, -0.31)), 0.082, 0.105),
    ]
    _add_tube_spline(bm, max_arch_pts, n_ring=16, sq_exp=0.75, ref_up=(0, 0, 1))

    # Step 1: Watertight Voxel Union of the base Cranium + Arches + Maxilla
    ob_base = _make_temp_obj("Cranium_Base_V5", bm)
    mr0 = ob_base.modifiers.new("Remesh_UnionBase", 'REMESH')
    mr0.mode = 'VOXEL'
    mr0.voxel_size = 0.012
    m_base = _apply_modifiers_to_mesh(ob_base, "_cranium_base_v5")
    _cleanup_temp_objs([ob_base])

    ob_work = bpy.data.objects.new("Cranium_Work_V5", m_base)
    bpy.context.scene.collection.objects.link(ob_work)
    temps = [ob_work]
    carvers = []

    # --- 2) SILKY-SMOOTH BEVELED ORGANIC CARVERS (ZERO JAGGED RIMS!) ---

    # A. Deep Beveled V-Slanted Angry Eye Sockets (exact `Skeletron_Head.png` contour + flared smooth rim!)
    for s in (-1.0, 1.0):
        eye_poly = [
            (s * 0.115, 0.215),
            (s * 0.320, 0.325),
            (s * 0.535, 0.455),
            (s * 0.585, 0.365),
            (s * 0.580, 0.210),
            (s * 0.495, 0.090),
            (s * 0.335, 0.055),
            (s * 0.155, 0.115),
        ]
        if s < 0:
            eye_poly = list(reversed(eye_poly))
        # Multi-slice loft: flared bevel mouth at front -> crisp orbital rim -> tapering deep bone funnel!
        y_slices = [
            (-1.10, 1.07, 1.07, 0.0, 0.0),
            (-0.58, 1.03, 1.03, 0.0, 0.0),
            (-0.46, 0.96, 0.95, 0.0, 0.0),
            (-0.30, 0.86, 0.84, -s * 0.02, 0.01),
            (-0.10, 0.66, 0.64, -s * 0.05, 0.02),
            ( 0.06, 0.40, 0.38, -s * 0.07, 0.03),
        ]
        carvers.append(_create_beveled_organic_carver(
            f"Carve_Eye_{'L' if s > 0 else 'R'}", eye_poly, y_slices, center_xz=(s * 0.35, 0.24)
        ))

    # B. Smooth Beveled Inverted-Heart Piriform Nasal Cavity (`Skeletron_Head.png` exact bounds!)
    nose_poly = [
        ( 0.000,  0.095),
        ( 0.065, -0.015),
        ( 0.115, -0.145),
        ( 0.125, -0.215),
        ( 0.045, -0.235),
        ( 0.000, -0.195),
        (-0.045, -0.235),
        (-0.125, -0.215),
        (-0.115, -0.145),
        (-0.065, -0.015),
    ]
    nose_slices = [
        (-1.10, 1.08, 1.06, 0.0, 0.0),
        (-0.56, 1.02, 1.01, 0.0, 0.0),
        (-0.45, 0.94, 0.94, 0.0, 0.0),
        (-0.24, 0.85, 0.88, 0.0, 0.01),
        (-0.04, 0.72, 0.78, 0.0, 0.02),
    ]
    carvers.append(_create_beveled_organic_carver("Carve_Nose_V5", nose_poly, nose_slices, center_xz=(0.0, -0.09)))

    # C. Concave Hard Palate Vault + Sub-Cranial Open Oral Cavity (separate clean solids!)
    for idx_p, (pc, pr) in enumerate([
        ((0.0, -0.22, -0.39), (0.31, 0.23, 0.19)),
        ((0.0,  0.02, -0.34), (0.33, 0.25, 0.19)),
    ]):
        bm_p = bmesh.new()
        _add_ellipsoid(bm_p, pc, pr, subdiv=3)
        carvers.append(_make_temp_obj(f"Carve_HardPalate_{idx_p}", bm_p))

    # D. TRUE OPEN ZYGOMATIC / TEMPORAL TUNNEL CARVER + Ear Canal + TMJ Fossa + Canine Fossa (non-overlapping!)
    for s in (-1.0, 1.0):
        tag = 'L' if s > 0 else 'R'
        bm_zt = bmesh.new()
        # Cleanly positioned inside arch loop (`x=0.60, y=-0.02`) so it opens the arch cleanly without grazing the rear temple!
        _add_ellipsoid(bm_zt, (s * 0.59, -0.03, -0.07), (0.062, 0.19, 0.28), subdiv=3, rot_deg=(0, s * -5, s * 4))
        carvers.append(_make_temp_obj(f"Carve_ZygTunnel_{tag}", bm_zt))

        bm_e1 = bmesh.new()
        _add_ellipsoid(bm_e1, (s * 0.54, 0.16, -0.055), (0.11, 0.052, 0.062), subdiv=2)
        carvers.append(_make_temp_obj(f"Carve_EarCanal_{tag}", bm_e1))

        bm_e2 = bmesh.new()
        _add_ellipsoid(bm_e2, (s * 0.48, 0.04, -0.155), (0.095, 0.072, 0.060), subdiv=2)
        carvers.append(_make_temp_obj(f"Carve_TMJ_{tag}", bm_e2))

        bm_e3 = bmesh.new()
        _add_ellipsoid(bm_e3, (s * 0.48, -0.46, -0.24), (0.13, 0.14, 0.095), subdiv=3, rot_deg=(0, s * -14, s * -16))
        carvers.append(_make_temp_obj(f"Carve_CanineFossa_{tag}", bm_e3))

    # E. Foramen Magnum (true spinal opening at the underside of the cranium base!)
    bm_fm = bmesh.new()
    _add_ellipsoid(bm_fm, (0.0, 0.24, -0.20), (0.16, 0.19, 0.18), subdiv=3)
    carvers.append(_make_temp_obj("Carve_ForamenMagnum", bm_fm))

    temps.extend(carvers)
    print(f"      [Cranium] Base watertight verts={len(m_base.vertices)}, applying {len(carvers)} manifold carvers...")
    for idx, c_ob in enumerate(carvers):
        mb = ob_work.modifiers.new(f"Bool_{idx}", 'BOOLEAN')
        mb.operation = 'DIFFERENCE'
        mb.object = c_ob
        mb.solver = 'EXACT'

    m_post = _apply_modifiers_to_mesh(ob_work, "_cranium_post_carve")
    print(f"      [Cranium] Post-Boolean verts={len(m_post.vertices)}")
    _cleanup_temp_objs(temps)

    # --- 3) ADD DELICATE RECESSED VOMER SEPTUM, NASAL CONCHAE & SHARP ANTERIOR NASAL SPINE ---
    bm_in = bmesh.new()
    bm_in.from_mesh(m_post)
    bpy.data.meshes.remove(m_post)

    # Thin gracefully tapered central Vomer nasal septum (`ref_up=(0,1,0)` -> razor-thin 11mm in X, deep in Y!)
    septum_pts = [
        (Vector((0.0, -0.30,  0.08)), 0.011, 0.075),
        (Vector((0.0, -0.35, -0.06)), 0.010, 0.085),
        (Vector((0.0, -0.40, -0.20)), 0.012, 0.065),
    ]
    _add_tube_spline(bm_in, septum_pts, n_ring=10, ref_up=(0, 1, 0))
    # Crisp Anterior Nasal Spine protruding subtly at bottom-center of nose opening!
    _add_ellipsoid(bm_in, (0.0, -0.50, -0.225), (0.020, 0.048, 0.024), subdiv=2)
    # Twin recessed Inferior Nasal Conchae (curved bone scrolls inside lateral nasal walls!)
    for s in (-1.0, 1.0):
        _add_ellipsoid(bm_in, (s * 0.082, -0.30, -0.145), (0.024, 0.088, 0.032), subdiv=2, rot_deg=(0, s * 24, 0))

    ob_rem = _make_temp_obj("Cranium_FinalRemesh_V5", bm_in)

    # ULTRA-HIGH-RES Watertight Voxel Remesh (`0.009m` -> ~125k silky-clean isotropic verts!) + gentle smooth
    mr = ob_rem.modifiers.new("Remesh_Cinema", 'REMESH')
    mr.mode = 'VOXEL'
    mr.voxel_size = 0.009
    ms = ob_rem.modifiers.new("Smooth_Cinema", 'SMOOTH')
    ms.factor = 0.42
    ms.iterations = 3

    m_cranium = _apply_modifiers_to_mesh(ob_rem, f"{prefix}_Cranium_Mesh")
    _cleanup_temp_objs([ob_rem])

    # Apply real 3D osteological sculpting (sutures, fractures, alveolar ridges, brow/foramina!)
    crevice_mask, porous_mask = _sculpt_cranium_micro_details_v5(m_cranium)

    # Bake high-precision EEVEE+Cycles Vertex Attributes (`Bone_Wear` + `Bone_Patina`)!
    def _cranium_macro_tone(pts, nrms):
        z_t = np_smoothstep(-0.35, 0.92, pts[:, 2])
        # Darker inside sockets & skull base; sun-worn pale ivory across crown, brow & cheekbones!
        depth_t = np_smoothstep(0.10, -0.58, pts[:, 1]) * 0.22
        return np.clip(0.28 + 0.56 * z_t + depth_t, 0.0, 1.0)

    bake_bone_vertex_attributes(
        m_cranium,
        extra_crevice=crevice_mask,
        extra_porous=porous_mask,
        macro_tone_fn=_cranium_macro_tone,
        curvature_scale=30.0,
        diffuse_iters=4,
    )
    return m_cranium


def build_cinema_mandible_v5(prefix="Skeletron"):
    """
    Build the COMPLETELY INDEPENDENT Anatomical U-Shaped Skeletron Mandible (Lower Jaw):
      - ZERO Boolean cut seam! Real open hollow horseshoe interior!
      - Stout iconic Terraria chin silhouette (`z` down to `-1.00`) matching `Skeletron_Head.png`
      - Crisp angular Gonial Corners -> Flattened Ascending Rami -> Twin Sharp Coronoid Processes
        (tucking cleanly INSIDE the hollow zygomatic arches!) + Mandibular Condyles articulating inside TMJ!
      - Pivots around TRUE anatomical TMJ axis `jaw_pivot = (0.0, 0.04, -0.16)`!
    """
    jaw_pivot = Vector((0.0, 0.04, -0.16))
    bm = bmesh.new()

    # 1) Thick Muscular Horseshoe Mandibular Body (left gonial angle -> stout chin -> right gonial angle!)
    body_pts = [
        (Vector((-0.465, -0.02, -0.64)), 0.068, 0.125),  # Left Gonial Angle
        (Vector((-0.440, -0.18, -0.73)), 0.072, 0.130),  # Left Molar Body
        (Vector((-0.385, -0.34, -0.79)), 0.076, 0.134),  # Left Premolar Body
        (Vector((-0.275, -0.45, -0.84)), 0.082, 0.138),  # Left Canine/Chin transition
        (Vector((-0.145, -0.51, -0.87)), 0.088, 0.140),  # Left Mental Tubercle
        (Vector(( 0.000, -0.53, -0.88)), 0.090, 0.140),  # Chin Symphysis (reaches z=-1.02 at bottom!)
        (Vector(( 0.145, -0.51, -0.87)), 0.088, 0.140),  # Right Mental Tubercle
        (Vector(( 0.275, -0.45, -0.84)), 0.082, 0.138),
        (Vector(( 0.385, -0.34, -0.79)), 0.076, 0.134),
        (Vector(( 0.440, -0.18, -0.73)), 0.072, 0.130),
        (Vector(( 0.465, -0.02, -0.64)), 0.068, 0.125),  # Right Gonial Angle
    ]
    _add_tube_spline(bm, body_pts, n_ring=18, sq_exp=0.72, ref_up=(0, 0, 1))

    # Crisp angular chin shield buttress (gives exact iconic sturdy square-rounded Terraria chin front!)
    _add_beveled_box(bm, (0.0, -0.48, -0.88), (0.36, 0.14, 0.21), rot_deg=(8, 0, 0), bevel_w=0.048, segments=3)

    # 2) Twin Anatomical Ascending Rami + Swept Coronoid Blades + TMJ Condyle Heads!
    #    IMPORTANT: `ref_up=(0, 1, 0)` aligns `rx` along X (thin lateral plate ~0.048m) and `rz` along Y (wide ~0.145m)!
    for s in (-1.0, 1.0):
        # Smoothly sculpted angular Gonial Corner (sweeps organically from body into ascending ramus!)
        _add_ellipsoid(bm, (s * 0.460, -0.03, -0.62), (0.065, 0.135, 0.135), subdiv=3, rot_deg=(-14, s * -6, 0))

        # Broad Laterally Flattened Ascending Ramus Plate sweeping gracefully upward-backward!
        ramus_pts = [
            (Vector((s * 0.458, -0.06, -0.64)), 0.054, 0.132),
            (Vector((s * 0.465, -0.06, -0.48)), 0.046, 0.145),
            (Vector((s * 0.468, -0.05, -0.31)), 0.042, 0.148),
        ]
        _add_tube_spline(bm, ramus_pts, n_ring=16, sq_exp=0.72, ref_up=(0, 1, 0))

        # Anterior Coronoid Process (swept triangular fin tucking cleanly INSIDE the detached Zygomatic Arch!)
        cor_pts = [
            (Vector((s * 0.456, -0.14, -0.34)), 0.038, 0.088),
            (Vector((s * 0.452, -0.15, -0.22)), 0.030, 0.062),
            (Vector((s * 0.448, -0.13, -0.11)), 0.020, 0.028),
        ]
        _add_tube_spline(bm, cor_pts, n_ring=12, sq_exp=0.74, ref_up=(0, 1, 0))

        # Posterior Condylar Neck + Transverse Oval Mandibular Condyle (pivots cleanly inside TMJ fossa!)
        cond_pts = [
            (Vector((s * 0.468,  0.03, -0.34)), 0.040, 0.065),
            (Vector((s * 0.474,  0.04, -0.23)), 0.036, 0.046),
            (Vector((s * 0.480,  0.04, -0.16)), 0.044, 0.044),
        ]
        _add_tube_spline(bm, cond_pts, n_ring=12, ref_up=(0, 1, 0))
        # Transverse TMJ Condyle roller head
        _add_ellipsoid(bm, (s * 0.480, 0.04, -0.16), (0.085, 0.050, 0.046), subdiv=3, rot_deg=(0, 0, s * -10))

    # Step 1: Watertight Union
    ob_raw = _make_temp_obj("Mandible_Raw_V5", bm)
    mr0 = ob_raw.modifiers.new("Remesh_Union", 'REMESH')
    mr0.mode = 'VOXEL'
    mr0.voxel_size = 0.011
    m_base = _apply_modifiers_to_mesh(ob_raw, "_mandible_base_v5")
    _cleanup_temp_objs([ob_raw])

    ob_work = bpy.data.objects.new("Mandible_Work_V5", m_base)
    bpy.context.scene.collection.objects.link(ob_work)

    # Step 2: Carve crisp U-shaped Mandibular Notch between Coronoid & Condyle + Flatten Tooth Ridge Top!
    bm_carve = bmesh.new()
    for s in (-1.0, 1.0):
        # Clean U-shaped Mandibular Notch between Coronoid (`y=-0.15`) and Condyle (`y=+0.04`)!
        _add_ellipsoid(bm_carve, (s * 0.46, -0.055, -0.175), (0.16, 0.068, 0.098), subdiv=3)
    ob_carve = _make_temp_obj("Mandible_NotchCarve", bm_carve)

    mb = ob_work.modifiers.new("Bool_Notch", 'BOOLEAN')
    mb.operation = 'DIFFERENCE'
    mb.object = ob_carve
    mb.solver = 'EXACT'

    mr = ob_work.modifiers.new("Remesh_Final", 'REMESH')
    mr.mode = 'VOXEL'
    mr.voxel_size = 0.0085
    ms = ob_work.modifiers.new("Smooth_Final", 'SMOOTH')
    ms.factor = 0.40
    ms.iterations = 3

    m_jaw = _apply_modifiers_to_mesh(ob_work, f"{prefix}_Mandible_Mesh")
    _cleanup_temp_objs([ob_work, ob_carve])

    # Apply detailed 3D Mandible micro-sculpting (in unified skull coordinates BEFORE pivot shift!)
    crevice_mask, porous_mask = _sculpt_mandible_micro_details_v5(m_jaw)

    # Bake Vertex Attributes BEFORE shifting coordinates to pivot space
    def _jaw_macro_tone(pts, nrms):
        front = np_smoothstep(-0.05, -0.54, pts[:, 1])
        top = np_smoothstep(-1.00, -0.55, pts[:, 2])
        return np.clip(0.28 + 0.34 * front + 0.24 * top, 0.0, 1.0)

    bake_bone_vertex_attributes(
        m_jaw,
        extra_crevice=crevice_mask,
        extra_porous=porous_mask,
        macro_tone_fn=_jaw_macro_tone,
        curvature_scale=30.0,
        diffuse_iters=4,
    )

    # Shift vertices into Jaw-bone local space (origin at TMJ jaw_pivot!)
    for v in m_jaw.vertices:
        v.co -= jaw_pivot
    m_jaw.update()
    return m_jaw, jaw_pivot


# ==============================================================================
# 2B. COMPLETE 24-TOOTH ANATOMICAL DENTITION (12 UPPER + 12 LOWER!)
# ==============================================================================

def _add_cinema_tooth(bm, pos, direction, width, depth, length, tooth_type="incisor",
                      tilt_deg=0.0, yaw_deg=0.0, chip=0.0, root_t_list=None):
    """
    Sculpt a museum-grade anatomical tooth with:
      - Embedded tapered root (`t < 0.16`) seated deep inside the alveolar socket
      - Narrowed cervical enamel collar (CEJ)
      - Type-specific crown anatomy: 'incisor' (curved labial wedge), 'fang' (wicked curved carnivore canine),
        'premolar' (bicuspid ridge), 'molar' (broad 4-cusp sculpted occlusal basin!)
    Appends per-vertex `root_t` (0=root/gumline -> 1=tip) to `root_t_list` for shader staining!
    """
    n_seg = 10
    n_ring = 16
    rot_m = Euler((0.0, math.radians(tilt_deg), math.radians(yaw_deg)), 'XYZ').to_matrix()
    d = (rot_m @ direction.normalized()).normalized()
    ref = Vector((0.0, -1.0, 0.0))
    if abs(d.dot(ref)) > 0.90:
        ref = Vector((1.0, 0.0, 0.0))
    # Rotate local dental arch frame so labial face always faces outward along the horseshoe!
    right = (Euler((0.0, 0.0, math.radians(yaw_deg)), 'XYZ').to_matrix() @ d.cross(ref)).normalized()
    fwd = right.cross(d).normalized()

    # Start root 0.055m inside alveolar bone so teeth NEVER float!
    root_embed = 0.055
    total_len = length + root_embed
    start_pos = pos - d * root_embed

    rings = []
    for s in range(n_seg + 1):
        t_all = s / n_seg
        # t_crown: <0 inside bone root, 0 at gumline, 1 at biting tip
        t = (t_all * total_len - root_embed) / max(length, 1e-4)

        if tooth_type == "fang":
            if t < 0.0:
                sw = 0.72 + 0.24 * (1.0 + t / (root_embed / length))
                sd = 0.72 + 0.24 * (1.0 + t / (root_embed / length))
            else:
                collar = 1.0 + 0.16 * math.sin(min(t, 0.30) * math.pi / 0.30)
                taper = 1.0 - (t ** 1.32) * 0.93
                sw = collar * taper
                sd = collar * taper * 0.96
            curve_off = fwd * (-0.032 * (max(0.0, t) ** 2.1))
        elif tooth_type == "molar":
            if t < 0.0:
                sw = 0.76 + 0.16 * (1.0 + t / (root_embed / length))
                sd = 0.76 + 0.16 * (1.0 + t / (root_embed / length))
            else:
                # Broad chunky molar crown tapering slightly near occlusal cusps
                sw = 0.90 + 0.16 * math.sin(t * math.pi * 0.85) - 0.10 * (t ** 3)
                sd = 0.92 + 0.14 * math.sin(t * math.pi * 0.85) - 0.12 * (t ** 3)
            curve_off = fwd * (-0.005 * (max(0.0, t) ** 2))
        else:  # incisor / premolar
            if t < 0.0:
                sw = 0.70 + 0.18 * (1.0 + t / (root_embed / length))
                sd = 0.74 + 0.18 * (1.0 + t / (root_embed / length))
            else:
                # Realistic cervical neck pinch (`t~0.08`), broad labial crown (`t~0.55`), chiseled biting edge!
                sw = 0.84 + 0.22 * math.sin(t * math.pi * 0.82) - 0.10 * (t ** 3)
                sd = 0.95 - 0.56 * (t ** 1.38)
            curve_off = fwd * (-0.012 * (max(0.0, t) ** 1.9))

        center = start_pos + d * (t_all * total_len) + curve_off
        ring = []
        rt_val = float(np.clip(t * 0.95 + 0.05, 0.0, 1.0))
        for r in range(n_ring):
            a = 2.0 * math.pi * r / n_ring
            ca, sa = math.cos(a), math.sin(a)
            sq = 0.82 if tooth_type == "fang" else (0.58 if tooth_type == "molar" else 0.62)
            # Enamel developmental flutes
            flute = 1.0 + (0.07 * math.cos(3.0 * a) if tooth_type == "fang" else 0.05 * math.cos(2.0 * a))
            vx = math.copysign(abs(ca) ** sq, ca) * (width * 0.5 * sw * flute)
            vy = math.copysign(abs(sa) ** sq, sa) * (depth * 0.5 * sd)
            dz = 0.0
            if tooth_type == "molar" and t > 0.75:
                # 4 sculpted cusps around perimeter + depressed central chewing basin!
                cusp = 0.014 * (math.cos(4.0 * a) * 0.5 + 0.5) * ((t - 0.75) / 0.25)
                dz += cusp
            if chip > 0.0 and t > 0.35:
                dz -= chip * ((t - 0.35) / 0.65) ** 2.2 * max(0.0, ca)
            v = bm.verts.new(center + right * vx + fwd * vy + d * dz)
            ring.append(v)
            if root_t_list is not None:
                root_t_list.append(rt_val)
        rings.append(ring)

    for s in range(n_seg):
        for r in range(n_ring):
            r2 = (r + 1) % n_ring
            bm.faces.new((rings[s][r], rings[s][r2], rings[s + 1][r2], rings[s + 1][r]))

    # Recessed occlusal cap center for molars / clean bevel cap for incisors & fangs
    c_bot = bm.verts.new(start_pos)
    if root_t_list is not None:
        root_t_list.append(0.0)
    tip_recess = -0.012 if tooth_type == "molar" else 0.004
    c_top = bm.verts.new(start_pos + d * (total_len + tip_recess) + curve_off)
    if root_t_list is not None:
        root_t_list.append(0.88 if tooth_type == "molar" else 1.0)
    for r in range(n_ring):
        r2 = (r + 1) % n_ring
        bm.faces.new((c_bot, rings[0][r2], rings[0][r]))
        bm.faces.new((c_top, rings[-1][r], rings[-1][r2]))


def build_cinema_dentition_v5(jaw_pivot, prefix="Skeletron"):
    """
    Build complete 24-tooth anatomical upper & lower horseshoe dentition:
      - Front 6 upper & lower match `Skeletron_Head.png`'s iconic chunky incisors + wicked curved fangs
      - Extends deep into the cheek with realistic sculpted premolars & 4-cusp molars (ZERO empty mouth sides!)
      - Bakes per-vertex `Bone_Patina.G` root-to-tip gradient for realistic gumline calculus -> ivory enamel shading!
    """
    # (x, y, z, width, depth, length, type, tilt_deg, yaw_deg, chip)
    upper_specs = [
        (-0.070, -0.495, -0.340, 0.104, 0.084, 0.150, "incisor",  -2.2,   6.0, 0.022),  # Central Incisor L (weathered chip!)
        ( 0.070, -0.495, -0.340, 0.104, 0.084, 0.154, "incisor",   1.8,  -6.0, 0.000),  # Central Incisor R
        (-0.205, -0.455, -0.345, 0.102, 0.094, 0.258, "fang",     -4.5,  22.0, 0.000),  # WICKED UPPER FANG L!
        ( 0.205, -0.455, -0.345, 0.102, 0.094, 0.262, "fang",      4.5, -22.0, 0.000),  # WICKED UPPER FANG R!
        (-0.318, -0.382, -0.352, 0.086, 0.082, 0.148, "premolar", -3.0,  42.0, 0.015),  # Premolar 1 L
        ( 0.318, -0.382, -0.352, 0.086, 0.082, 0.145, "premolar",  3.2, -42.0, 0.000),  # Premolar 1 R
        (-0.385, -0.285, -0.358, 0.084, 0.084, 0.132, "premolar", -2.0,  62.0, 0.000),  # Premolar 2 L
        ( 0.385, -0.285, -0.358, 0.084, 0.084, 0.130, "premolar",  2.0, -62.0, 0.012),  # Premolar 2 R
        (-0.412, -0.175, -0.362, 0.102, 0.106, 0.122, "molar",    -1.0,  80.0, 0.000),  # Molar 1 L
        ( 0.412, -0.175, -0.362, 0.102, 0.106, 0.122, "molar",     1.0, -80.0, 0.000),  # Molar 1 R
        (-0.408, -0.055, -0.362, 0.106, 0.108, 0.115, "molar",     0.0,  88.0, 0.000),  # Molar 2 L
        ( 0.408, -0.055, -0.362, 0.106, 0.108, 0.115, "molar",     0.0, -88.0, 0.000),  # Molar 2 R
    ]
    bm_u = bmesh.new()
    rt_u = []
    for px, py, pz, w, dp, ln, ttype, tilt, yaw, chip in upper_specs:
        _add_cinema_tooth(bm_u, Vector((px, py, pz)), Vector((0.0, 0.05, -1.0)),
                          w, dp, ln, ttype, tilt, yaw, chip, root_t_list=rt_u)
    bmesh.ops.recalc_face_normals(bm_u, faces=bm_u.faces)
    m_upper = bpy.data.meshes.new(f"{prefix}_UpperTeeth_Mesh")
    bm_u.to_mesh(m_upper)
    bm_u.free()
    set_smooth(m_upper)
    rt_u_arr = np.array(rt_u, dtype=np.float64)
    bake_bone_vertex_attributes(
        m_upper,
        macro_tone_fn=lambda pts, nrms: rt_u_arr,
        curvature_scale=18.0,
        diffuse_iters=2,
    )

    lower_specs = [
        (-0.058, -0.495, -0.735, 0.082, 0.074, 0.122, "incisor",   1.6,   5.0, 0.000),
        ( 0.058, -0.495, -0.735, 0.082, 0.074, 0.118, "incisor",  -2.2,  -5.0, 0.016),
        (-0.162, -0.462, -0.728, 0.082, 0.074, 0.124, "incisor",   2.6,  16.0, 0.000),
        ( 0.162, -0.462, -0.728, 0.082, 0.074, 0.122, "incisor",  -2.4, -16.0, 0.000),
        (-0.270, -0.398, -0.715, 0.090, 0.084, 0.198, "fang",      4.8,  34.0, 0.000),  # Sharp Lower Fang L
        ( 0.270, -0.398, -0.715, 0.090, 0.084, 0.194, "fang",     -4.8, -34.0, 0.000),  # Sharp Lower Fang R
        (-0.348, -0.308, -0.692, 0.082, 0.080, 0.126, "premolar",  2.5,  55.0, 0.000),
        ( 0.348, -0.308, -0.692, 0.082, 0.080, 0.124, "premolar", -2.5, -55.0, 0.010),
        (-0.390, -0.198, -0.662, 0.098, 0.100, 0.118, "molar",     1.0,  76.0, 0.000),
        ( 0.390, -0.198, -0.662, 0.098, 0.100, 0.118, "molar",    -1.0, -76.0, 0.000),
        (-0.405, -0.082, -0.630, 0.102, 0.104, 0.112, "molar",     0.0,  86.0, 0.000),
        ( 0.405, -0.082, -0.630, 0.102, 0.104, 0.112, "molar",     0.0, -86.0, 0.000),
    ]
    bm_l = bmesh.new()
    rt_l = []
    for px, py, pz, w, dp, ln, ttype, tilt, yaw, chip in lower_specs:
        _add_cinema_tooth(bm_l, Vector((px, py, pz)) - jaw_pivot, Vector((0.0, 0.06, 1.0)),
                          w, dp, ln, ttype, tilt, yaw, chip, root_t_list=rt_l)
    bmesh.ops.recalc_face_normals(bm_l, faces=bm_l.faces)
    m_lower = bpy.data.meshes.new(f"{prefix}_LowerTeeth_Mesh")
    bm_l.to_mesh(m_lower)
    bm_l.free()
    set_smooth(m_lower)
    rt_l_arr = np.array(rt_l, dtype=np.float64)
    bake_bone_vertex_attributes(
        m_lower,
        macro_tone_fn=lambda pts, nrms: rt_l_arr,
        curvature_scale=18.0,
        diffuse_iters=2,
    )
    return m_upper, m_lower


def build_cranial_void_v5(name="Skeletron_CavityVoid_Mesh"):
    """
    Recessed deep abyssal braincase light-blocker ONLY — tucked cleanly INSIDE the deep neurocranium
    so real sculpted bone orbital walls, nasal conchae & hard palate remain fully visible in 4K close-ups!
    """
    bm = bmesh.new()
    # Deep cranial core well behind orbital rims (blocks backlit daylight leak through eye/nose apices!)
    _add_ellipsoid(bm, (0.0, 0.14, 0.24), (0.44, 0.34, 0.38), subdiv=3)
    # Recessed deep orbital apices (`y = -0.02`, far behind the front rim at `y = -0.56`!)
    for s in (-1.0, 1.0):
        _add_ellipsoid(bm, (s * 0.30, -0.03, 0.24), (0.18, 0.11, 0.15), subdiv=2)
    # Deep rear nasopharynx blocker (far behind vomer septum & nasal conchae!)
    _add_ellipsoid(bm, (0.0, 0.04, -0.06), (0.14, 0.12, 0.16), subdiv=2)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    set_smooth(mesh)
    return mesh


# ==============================================================================
# 3. DIFFERENTIATED DUAL-SHAFT ARMS, MUSEUM CARPAL HANDS & INTERLOCKING PHALANGES
# ==============================================================================

def _sculpt_long_bone_surface_v5(mesh, length, crack_seed=1.0, is_forearm=False):
    """
    Apply realistic cortical bone striations, weathered longitudinal cracks, localized
    metaphyseal trabecular porosity (concentrated near joint epiphyses!), and battle chips!
    Returns (crevice_mask, porous_mask) for Vertex Attribute baking!
    """
    n = len(mesh.vertices)
    co = np.empty(n * 3, dtype=np.float64)
    no = np.empty(n * 3, dtype=np.float64)
    mesh.vertices.foreach_get("co", co)
    mesh.vertices.foreach_get("normal", no)
    pts = co.reshape((n, 3))
    nrms = no.reshape((n, 3))
    x, y, z = pts[:, 0], pts[:, 1], pts[:, 2]

    # Protect smooth articular joint surfaces at very tips (`y < 0.06` or `y > length - 0.06`)
    joint_shield = np_smoothstep(0.03, 0.14, y) * (1.0 - np_smoothstep(length - 0.14, length - 0.03, y))

    # Longitudinal cortical bone flutes (stretched strongly along Y bone axis!)
    flutes = np_fbm3(x * 18.0 + crack_seed, y * 2.8, z * 18.0 - crack_seed, octaves=3) * 0.0085

    # Jagged multi-frequency ancient dry-bone hairline fractures (sharp, subtle & organic — NEVER wavy noodles!)
    jag1 = 0.016 * np_fbm3(y * 6.5 + crack_seed, x * 4.0, z * 4.0, octaves=3)
    c_path1 = (x + 0.175) + 0.055 * (y - 0.95) + jag1
    crack1 = (np.exp(-(c_path1 / 0.0048) ** 2)
              * np_smoothstep(0.55, 0.72, y) * (1.0 - np_smoothstep(1.18, 1.35, y))
              * np_smoothstep(-0.02, -0.06, z))
    jag2 = 0.014 * np_fbm3(y * 7.2 - crack_seed, x * 4.0, z * 4.0, octaves=3)
    c_path2 = (x - 0.170) - 0.045 * (y - 1.25) + jag2
    crack2 = (np.exp(-(c_path2 / 0.0046) ** 2)
              * np_smoothstep(0.88, 1.04, y) * (1.0 - np_smoothstep(1.48, 1.64, y))
              * np_smoothstep(0.02, 0.06, z))

    # Subtle asymmetric battle notches along outer shaft edges
    ny1 = 0.78 if not is_forearm else 0.96
    ny2 = 1.46 if not is_forearm else 1.58
    chip1 = np.exp(-(((y - ny1) / 0.032) ** 2 + ((x + 0.23) / 0.052) ** 2)) * 0.015
    chip2 = np.exp(-(((y - ny2) / 0.028) ** 2 + ((x - 0.22) / 0.048) ** 2)) * 0.012

    # Metaphyseal trabecular bone porosity (authentic spongy-bone rough texture near both bone ends!)
    t_y = y / max(length, 1e-4)
    meta_zone = np.clip(
        np.exp(-((t_y - 0.14) / 0.09) ** 2) + np.exp(-((t_y - 0.86) / 0.09) ** 2),
        0.0, 1.0
    )
    porous_zone = np.clip(0.16 + 0.72 * meta_zone + 0.30 * (crack1 + crack2), 0.0, 1.0)
    pits = np.clip(np_ridged3(x * 14.0 + crack_seed * 1.7, y * 9.5, z * 14.0, octaves=2) - 0.45, 0.0, 1.0) * -0.010 * porous_zone

    cracks_all = np.clip(crack1 + crack2, 0.0, 1.0)
    disp = (flutes + pits - cracks_all * 0.011 - chip1 - chip2) * joint_shield
    pts += nrms * disp[:, None]
    mesh.vertices.foreach_set("co", pts.ravel())
    mesh.update()

    crevice_mask = np.clip(cracks_all * 0.75 + (chip1 + chip2) * 26.0, 0.0, 1.0) * joint_shield
    return crevice_mask, porous_zone


def build_cinema_upper_arm_v5(name="Skeletron_UpperArm_Mesh", length=2.15, side=1.0):
    """
    Anatomically Differentiated Terraria Dual-Shaft UPPER ARM (Humerus-inspired dual-bone boss anatomy):
      - Preserves classic `Arm_Bone.png` dual-shaft almond fenestration silhouette
      - Proximal Shoulder End (`y=0`): Sculpted bulbous Humeral Head + Greater/Lesser Tubercles + authentic
        longitudinal Bicipital Groove (ZERO weird spoon-scooped oval hole!)
      - Asymmetric bowed & twisted dual cortical shafts with sharp opposing Interosseous Crests
      - Distal Elbow End (`y=length`): Flared asymmetric Epicondyles + smooth projecting Trochlea/Capitulum
        articular roller seated cleanly INTO Forearm's concave elbow cradle (ZERO black gap!)
    """
    bm = bmesh.new()
    sep = 0.132
    bow = 0.062

    # Two asymmetric organically bowed & twisted cortical bone shafts with triangular interosseous crests!
    shaft_specs = [
        (-1.0, 0.088, 0.082, 0.022,  0.00),   # Outer/lateral shaft (slightly stouter with deltoid swell!)
        ( 1.0, 0.078, 0.074, -0.018, math.pi),  # Inner/medial shaft (gracefully bowed)
    ]
    for s_dir, r_base_x, r_base_z, twist_z, crest_ang in shaft_specs:
        pts_r = []
        n_s = 18
        for i in range(n_s + 1):
            t = i / n_s
            yy = 0.14 + t * (length - 0.28)
            w0 = math.exp(-((t / 0.17) ** 2))
            w1 = math.exp(-(((1.0 - t) / 0.17) ** 2))
            # Asymmetric deltoid tuberosity flare on outer shaft around t~0.35
            deltoid = 0.018 * math.exp(-((t - 0.34) / 0.12) ** 2) if s_dir < 0 else 0.0
            xx = s_dir * (sep + bow * (math.sin(t * math.pi) ** 0.88)) + s_dir * deltoid
            zz = twist_z * math.sin(t * math.pi * 1.65)
            rx = r_base_x + 0.056 * w0 + 0.048 * w1 + deltoid * 0.7
            rz = r_base_z + 0.050 * w0 + 0.044 * w1
            pts_r.append((Vector((xx, yy, zz)), rx, rz))
        _add_tube_spline(bm, pts_r, n_ring=16, flute_amp=0.09, flute_freq=4,
                         tri_crest=0.18, crest_angle=crest_ang)

    # Proximal Shoulder Epiphysis (`y = 0.00..0.46`): Bold Humeral Head + Greater & Lesser Tubercles!
    _add_ellipsoid(bm, (0.0, 0.24, 0.0), (0.27, 0.24, 0.165), subdiv=3)
    _add_ellipsoid(bm, (0.0, 0.44, 0.0), (0.21, 0.19, 0.125), subdiv=3)
    # Medial bulbous Humeral Head (slightly larger rounded dome!)
    _add_ellipsoid(bm, ( side * 0.145, 0.12, 0.02), (0.175, 0.195, 0.175), subdiv=3)
    # Lateral sculpted Greater Tubercle + Deltoid Crest transition
    _add_ellipsoid(bm, (-side * 0.175, 0.16, -0.02), (0.145, 0.165, 0.155), subdiv=3)
    _add_ellipsoid(bm, (-side * 0.115, 0.24, -0.08), (0.095, 0.135, 0.095), subdiv=2)  # Lesser Tubercle

    # Distal Elbow Epiphysis (`y = length - 0.36..length + 0.04`):
    # Flared Medial & Lateral Epicondyles + smooth projecting Trochlea articular roller at `y = length`!
    _add_ellipsoid(bm, (0.0, length - 0.20, 0.0), (0.26, 0.18, 0.150), subdiv=3)
    _add_ellipsoid(bm, ( side * 0.205, length - 0.15,  0.01), (0.132, 0.140, 0.135), subdiv=3)  # Medial Epicondyle
    _add_ellipsoid(bm, (-side * 0.190, length - 0.16, -0.01), (0.122, 0.135, 0.130), subdiv=3)  # Lateral Epicondyle
    # Projecting smooth rounded Trochlea/Capitulum articular head right at joint center `y = length`!
    _add_ellipsoid(bm, (0.0, length - 0.02, 0.0), (0.165, 0.135, 0.132), subdiv=3)

    ob_raw = _make_temp_obj("UpperArm_V5_Raw", bm)
    mr0 = ob_raw.modifiers.new("Remesh_Union", 'REMESH')
    mr0.mode = 'VOXEL'
    mr0.voxel_size = 0.011
    m_wt = _apply_modifiers_to_mesh(ob_raw, "_upperarm_wt")
    _cleanup_temp_objs([ob_raw])

    ob_tmp = bpy.data.objects.new("UpperArm_V5_Work", m_wt)
    bpy.context.scene.collection.objects.link(ob_tmp)

    # Subtle authentic anatomical fossae ONLY (Bicipital groove at shoulder + Olecranon/Coronoid fossae above elbow!)
    bm_c = bmesh.new()
    # Bicipital intertubercular groove (longitudinal furrow on anterior shoulder, NOT a flat spoon hole!)
    _add_ellipsoid(bm_c, (-side * 0.02, 0.22, -0.155), (0.045, 0.18, 0.055), subdiv=2, rot_deg=(0, 0, side * 10))
    # Dorsal Olecranon Fossa & gentle shallow Anterior Coronoid Fossa cleanly above the Trochlea
    _add_ellipsoid(bm_c, (0.0, length - 0.26,  0.155), (0.088, 0.125, 0.062), subdiv=2)
    _add_ellipsoid(bm_c, (0.0, length - 0.25, -0.162), (0.065, 0.105, 0.044), subdiv=2)
    ob_c = _make_temp_obj("UpperArm_V5_Carve", bm_c)

    mb = ob_tmp.modifiers.new("Bool_Fossae", 'BOOLEAN')
    mb.operation = 'DIFFERENCE'
    mb.object = ob_c
    mb.solver = 'EXACT'

    mr = ob_tmp.modifiers.new("Remesh_Hi", 'REMESH')
    mr.mode = 'VOXEL'
    mr.voxel_size = 0.0095
    ms = ob_tmp.modifiers.new("Smooth_Hi", 'SMOOTH')
    ms.factor = 0.38
    ms.iterations = 3

    mesh = _apply_modifiers_to_mesh(ob_tmp, name)
    _cleanup_temp_objs([ob_tmp, ob_c])

    crev, por = _sculpt_long_bone_surface_v5(mesh, length, crack_seed=1.7 if side > 0 else 4.3, is_forearm=False)
    bake_bone_vertex_attributes(
        mesh,
        extra_crevice=crev,
        extra_porous=por,
        macro_tone_fn=lambda pts, nrms: np.clip(0.32 + 0.50 * np.sin(np.clip(pts[:, 1] / length, 0.0, 1.0) * math.pi), 0.0, 1.0),
        curvature_scale=26.0,
        diffuse_iters=3,
    )
    return mesh


def build_cinema_forearm_v5(name="Skeletron_Forearm_Mesh", length=2.15, side=1.0):
    """
    Anatomically Differentiated Terraria Dual-Shaft FOREARM (Radius + Ulna boss anatomy):
      - Proximal Elbow End (`y=0`): Sculpted Ulnar Olecranon Hood wrapping around the elbow + concave
        articular Trochlear Cradle that hugs the UpperArm's Trochlea seamlessly (ZERO black gap at ANY angle!)
      - Classic `Arm_Bone.png` dual-shaft cutout with distinct thick Ulna & bowed Radius + sharp Interosseous Crests
      - Distal Wrist End (`y=length`): Broad flared Distal Radius + Ulnar Head + projecting Radial & Ulnar
        Styloid Processes cupping a smooth concave Radiocarpal Wrist Socket (ZERO gap into Carpal Wrist!)
    """
    bm = bmesh.new()
    sep = 0.130
    bow = 0.068

    # Distinct Radius (lateral, tapers near elbow, flares wide at wrist!) & Ulna (medial, stout at elbow, sleek at wrist!)
    shaft_specs = [
        (-side, 0.076, 0.072, 0.088, 0.118,  0.022,  0.0),      # Radius (flares distally at wrist!)
        ( side, 0.088, 0.082, 0.112, 0.082, -0.020, math.pi),   # Ulna (stouter proximally at elbow!)
    ]
    for s_dir, rx_mid, rz_mid, w_prox, w_dist, twist_z, crest_ang in shaft_specs:
        pts_r = []
        n_s = 18
        for i in range(n_s + 1):
            t = i / n_s
            yy = 0.16 + t * (length - 0.30)
            w0 = math.exp(-((t / 0.18) ** 2))
            w1 = math.exp(-(((1.0 - t) / 0.18) ** 2))
            xx = s_dir * (sep + bow * (math.sin(t * math.pi) ** 0.85))
            zz = twist_z * math.sin(t * math.pi * 1.8)
            rx = rx_mid + (w_prox - rx_mid) * w0 + (w_dist - rx_mid) * w1
            rz = rz_mid + (w_prox * 0.90 - rz_mid) * w0 + (w_dist * 0.88 - rz_mid) * w1
            pts_r.append((Vector((xx, yy, zz)), rx, rz))
        _add_tube_spline(bm, pts_r, n_ring=16, flute_amp=0.10, flute_freq=4,
                         tri_crest=0.22, crest_angle=crest_ang)

    # Proximal Elbow Cradle (`y = -0.04..0.42`):
    # Sturdy Ulnar Olecranon Process curving subtly up on the dorsal/outer side + Radial Head!
    _add_ellipsoid(bm, (0.0, 0.24, 0.0), (0.25, 0.21, 0.155), subdiv=3)
    # Protective Olecranon Elbow Peak on the dorsal (`+Z`) & outer elbow side
    _add_ellipsoid(bm, ( side * 0.135, 0.08,  0.075), (0.145, 0.165, 0.135), subdiv=3, rot_deg=(-18, 0, 0))
    _add_ellipsoid(bm, ( 0.00,         0.04,  0.095), (0.155, 0.145, 0.105), subdiv=3)
    # Disc-shaped Radial Head articulating cleanly alongside Ulna
    _add_ellipsoid(bm, (-side * 0.155, 0.12, -0.015), (0.135, 0.125, 0.128), subdiv=3)

    # Distal Wrist Epiphysis (`y = length - 0.34..length + 0.05`):
    # Broad Flared Distal Radius + Ulnar Head + projecting Styloid Processes that hug the carpal wrist!
    _add_ellipsoid(bm, (0.0, length - 0.16, 0.0), (0.295, 0.175, 0.155), subdiv=3)
    # Radial Styloid Process (prominent distal-lateral wing cupping thumb side of wrist!)
    _add_ellipsoid(bm, (-side * 0.245, length - 0.06, -0.01), (0.105, 0.145, 0.120), subdiv=3, rot_deg=(0, 0, side * 14))
    # Ulnar Styloid Process (smaller distal-medial wing cupping pinky side of wrist!)
    _add_ellipsoid(bm, ( side * 0.235, length - 0.07,  0.01), (0.095, 0.130, 0.112), subdiv=3, rot_deg=(0, 0, -side * 12))

    ob_raw = _make_temp_obj("Forearm_V5_Raw", bm)
    mr0 = ob_raw.modifiers.new("Remesh_Union", 'REMESH')
    mr0.mode = 'VOXEL'
    mr0.voxel_size = 0.011
    m_wt = _apply_modifiers_to_mesh(ob_raw, "_forearm_wt")
    _cleanup_temp_objs([ob_raw])

    ob_tmp = bpy.data.objects.new("Forearm_V5_Work", m_wt)
    bpy.context.scene.collection.objects.link(ob_tmp)

    # Carve matching CONCAVE Trochlear Cup at elbow (`y=0`) + shallow Radiocarpal Wrist Cup at wrist (`y=length`)!
    bm_c = bmesh.new()
    # Snug concave Elbow Trochlear Cup matching UpperArm's Trochlea (`radius ~ 0.165, 0.135, 0.132`)!
    _add_ellipsoid(bm_c, (0.0, -0.04, -0.02), (0.165, 0.145, 0.125), subdiv=3)
    # Shallow concave Radiocarpal Wrist Articular Socket (cradles Lunate/Scaphoid cleanly, NO black tunnel!)
    _add_ellipsoid(bm_c, (0.0, length + 0.055, 0.0), (0.185, 0.095, 0.105), subdiv=3)
    # Subtle Dorsal Wrist Extensor Tendon Grooves (fine anatomical realism on back of wrist!)
    for gx in (-0.11, 0.0, 0.11):
        _add_ellipsoid(bm_c, (gx, length - 0.16, 0.155), (0.032, 0.14, 0.035), subdiv=2)
    ob_c = _make_temp_obj("Forearm_V5_Carve", bm_c)

    mb = ob_tmp.modifiers.new("Bool_Sockets", 'BOOLEAN')
    mb.operation = 'DIFFERENCE'
    mb.object = ob_c
    mb.solver = 'EXACT'

    mr = ob_tmp.modifiers.new("Remesh_Hi", 'REMESH')
    mr.mode = 'VOXEL'
    mr.voxel_size = 0.0095
    ms = ob_tmp.modifiers.new("Smooth_Hi", 'SMOOTH')
    ms.factor = 0.38
    ms.iterations = 3

    mesh = _apply_modifiers_to_mesh(ob_tmp, name)
    _cleanup_temp_objs([ob_tmp, ob_c])

    crev, por = _sculpt_long_bone_surface_v5(mesh, length, crack_seed=2.9 if side > 0 else 6.1, is_forearm=True)
    bake_bone_vertex_attributes(
        mesh,
        extra_crevice=crev,
        extra_porous=por,
        macro_tone_fn=lambda pts, nrms: np.clip(0.32 + 0.50 * np.sin(np.clip(pts[:, 1] / length, 0.0, 1.0) * math.pi), 0.0, 1.0),
        curvature_scale=26.0,
        diffuse_iters=3,
    )
    return mesh


def build_cinema_multi_carpal_palm_v5(name, side=1.0):
    """
    Museum-Grade Anatomical Skeletal Hand Wrist & Palm (`Skeletron_Hand_(NPC).png` silhouette):
      - ZERO inflated soap bubbles! 8 individually chiseled faceted Carpal Bones (Scaphoid, Lunate,
        Triquetrum, Pisiform, Trapezium, Trapezoid, Capitate, Hamate + Palmar Hook of Hamate!)
      - TRUE 3D Carpal Arch: domed stone-masonry Dorsal (+Z) back vs deeply concave Palmar (-Z) Carpal Tunnel!
      - Proximal carpal condyle extends cleanly to `y=0.01` to seat snugly inside Forearm's wrist cup (ZERO black gap!)
      - 5 slender hourglass-waisted Metacarpal Bone Shafts with WIDE OPEN interosseous daylight spaces &
        bicondylar MCP Knuckle Heads with collateral ligament pits!
    """
    bm = bmesh.new()

    # 1) Recessed Thin Dorsal Intercarpal Bridge (keeps mesh watertight without inflating palmar tunnel!)
    _add_ellipsoid(bm, (0.0, 0.17, 0.032), (0.265, 0.125, 0.042), subdiv=3)

    # 2) 8 Anatomically Differentiated Faceted Carpal Stones arranged in a TRUE 3D Carpal Arch!
    #    Note: `+Z` = Dorsal (convex arch), `-Z` = Palmar (concave Carpal Tunnel!)
    #    `-side * X` = Radial (Thumb side), `+side * X` = Ulnar (Pinky side)
    carpals = [
        # Proximal Row (forms smooth oval convex wrist condyle at y=0.03..0.16 seating into Forearm!)
        # (x, y, z, (sx, sy, sz), (rx, ry, rz), bevel, seed)
        (-side * 0.215, 0.115,  0.008, (0.168, 0.168, 0.142), ( 8,  12, -18), 0.038, 1.1),  # Scaphoid (radial)
        (-side * 0.055, 0.078,  0.032, (0.178, 0.164, 0.146), ( 4,   2,   4), 0.040, 2.3),  # Lunate (center-proximal dome)
        ( side * 0.112, 0.098,  0.024, (0.164, 0.154, 0.138), (-6,  -8,  14), 0.036, 3.5),  # Triquetrum (ulnar)
        ( side * 0.205, 0.142, -0.036, (0.112, 0.108, 0.105), ( 8, -12,  16), 0.034, 4.7),  # Pisiform (tucked clean palmar pea-bone!)

        # Distal Row (interlocking with the 5 metacarpal bases!)
        (-side * 0.270, 0.235, -0.022, (0.164, 0.158, 0.142), ( 6,  16, -22), 0.036, 5.9),  # Trapezium (thumb saddle!)
        (-side * 0.125, 0.225,  0.032, (0.150, 0.150, 0.138), ( 2,   6,  -8), 0.034, 6.4),  # Trapezoid (index base)
        ( side * 0.025, 0.220,  0.040, (0.172, 0.184, 0.150), ( 0,  -2,   2), 0.038, 7.2),  # Capitate (central keystone!)
        ( side * 0.182, 0.228,  0.016, (0.166, 0.168, 0.144), (-6, -12,  16), 0.036, 8.8),  # Hamate (ring/pinky base)
    ]
    for cx, cy, cz, sz, rot, bev, sd in carpals:
        _add_faceted_carpal_stone(bm, (cx, cy, cz), sz, rot_deg=rot, bevel_w=bev, seed=sd)

    # Signature Palmar Hook of Hamate & Trapezium Tubercle (flanks the deep concave Carpal Tunnel on `-Z`!)
    _add_ellipsoid(bm, ( side * 0.175, 0.242, -0.056), (0.042, 0.052, 0.052), subdiv=3)
    _add_ellipsoid(bm, (-side * 0.258, 0.232, -0.058), (0.044, 0.050, 0.048), subdiv=3)

    # 3) 4 Slender Hourglass Skeletal Metacarpal Bone Shafts (WIDE OPEN interosseous daylight spaces!)
    #    Notice subtle anatomical palmar arch curve (Middle/Ring slightly more dorsal `+Z`, Index/Pinky curved forward `-Z`!)
    meta_specs = [
        (-side * 0.22, -side * 0.34, 0.62,  0.002, 0.052),  # Index Metacarpal
        (-side * 0.06, -side * 0.11, 0.66,  0.022, 0.055),  # Middle Metacarpal (longest, arches dorsally!)
        ( side * 0.09,  side * 0.13, 0.64,  0.016, 0.052),  # Ring Metacarpal
        ( side * 0.23,  side * 0.34, 0.59, -0.004, 0.048),  # Pinky Metacarpal
    ]
    for sx, ex, ey, arch_z, rm in meta_specs:
        pts_m = [
            (Vector((sx, 0.25, arch_z * 0.5)), rm * 1.48, rm * 1.38),           # Flared carpal base
            (Vector((sx * 0.65 + ex * 0.35, 0.38, arch_z + 0.010)), rm * 0.78, rm * 0.86),  # Sleek narrow hourglass waist!
            (Vector((sx * 0.30 + ex * 0.70, 0.51, arch_z + 0.008)), rm * 0.84, rm * 0.90),
            (Vector((ex, ey, arch_z * 0.6)), rm * 1.44, rm * 1.36),             # Bold MCP knuckle head!
        ]
        _add_tube_spline(bm, pts_m, n_ring=14, flute_amp=0.10, flute_freq=4,
                         tri_crest=0.18, crest_angle=math.pi * 0.5)
        # Sculpted Bicondylar MCP Knuckle Head (smooth spherical articular dome + twin collateral tubercles!)
        _add_ellipsoid(bm, (ex, ey, arch_z * 0.6), (rm * 1.38, rm * 1.42, rm * 1.38), subdiv=3)
        for kx in (-rm * 0.68, rm * 0.68):
            _add_ellipsoid(bm, (ex + kx, ey - 0.022, arch_z * 0.6 + 0.008), (rm * 0.72, rm * 0.88, rm * 0.88), subdiv=2)

    # 4) Bold Sculpted Opposable Thumb Metacarpal + Saddle Base + MCP Knuckle!
    pts_th = [
        (Vector((-side * 0.29, 0.24, -0.028)), 0.076, 0.070),
        (Vector((-side * 0.38, 0.31, -0.024)), 0.054, 0.056),
        (Vector((-side * 0.47, 0.39, -0.022)), 0.080, 0.076),
    ]
    _add_tube_spline(bm, pts_th, n_ring=14, flute_amp=0.09, flute_freq=4, tri_crest=0.14)
    _add_ellipsoid(bm, (-side * 0.47, 0.39, -0.022), (0.082, 0.084, 0.080), subdiv=3)

    ob_raw = _make_temp_obj("Palm_V5_Raw", bm)
    mr0 = ob_raw.modifiers.new("Remesh_Union", 'REMESH')
    mr0.mode = 'VOXEL'
    mr0.voxel_size = 0.0085
    m_wt = _apply_modifiers_to_mesh(ob_raw, "_palm_wt")
    _cleanup_temp_objs([ob_raw])

    ob_tmp = bpy.data.objects.new("Palm_V5_Work", m_wt)
    bpy.context.scene.collection.objects.link(ob_tmp)

    # Carve deep concave Palmar Carpal Tunnel trough (`z < -0.05`) + collateral ligament pits on knuckles!
    bm_c = bmesh.new()
    _add_ellipsoid(bm_c, (0.0, 0.17, -0.105), (0.145, 0.135, 0.072), subdiv=3)
    ob_c = _make_temp_obj("Palm_V5_Carve", bm_c)

    mb = ob_tmp.modifiers.new("Bool_Tunnel", 'BOOLEAN')
    mb.operation = 'DIFFERENCE'
    mb.object = ob_c
    mb.solver = 'EXACT'

    mr = ob_tmp.modifiers.new("Remesh_Hi", 'REMESH')
    mr.mode = 'VOXEL'
    mr.voxel_size = 0.0075
    ms = ob_tmp.modifiers.new("Smooth_Hi", 'SMOOTH')
    ms.factor = 0.36
    ms.iterations = 3  # Organic rounded osteological carpal facets with crisp dark crevices!

    mesh = _apply_modifiers_to_mesh(ob_tmp, name)
    _cleanup_temp_objs([ob_tmp, ob_c])

    crev, por = _sculpt_long_bone_surface_v5(mesh, 0.72, crack_seed=3.5 if side > 0 else 5.8, is_forearm=False)
    bake_bone_vertex_attributes(
        mesh,
        extra_crevice=crev,
        extra_porous=por,
        macro_tone_fn=lambda pts, nrms: np.clip(0.30 + 0.45 * np_smoothstep(-0.08, 0.10, pts[:, 2]) + 0.20 * np_smoothstep(0.05, 0.65, pts[:, 1]), 0.0, 1.0),
        curvature_scale=30.0,
        diffuse_iters=3,
    )
    return mesh


def build_cinema_phalanx_v5(name, length=0.40, radius=0.056, is_tip=False):
    """
    Interlocking Museum-Grade Articulated Bony Phalanx Segment (ZERO cut-off breadsticks / ZERO pencil cones!):
      - Anatomical D-shaped cross-section: flat/concave palmar flexor groove (-Z) + rounded dorsal ridge (+Z)
      - Proximal End (`y=0`): Flared base with CARVED CONCAVE ARTICULAR CUP that smoothly receives parent knuckle!
      - Distal End (non-tip): Sculpted BICONDYLAR TROCHLEAR PULLEY HEAD with crisp central sagittal groove!
      - Distal Tip (`is_tip=True`): Rugged curved ancient bony claw/ungual phalanx (flared articular base ->
        sleek waist -> slightly hooked chiseled bony claw-tuft tip!)
    """
    bm = bmesh.new()
    # Tiny natural articular clearance (`0.010m`) so joints read cleanly without clipping!
    y0 = 0.010
    y1 = length - (0.004 if is_tip else 0.008)
    span = max(y1 - y0, 0.12)

    if is_tip:
        # Rugged hooked ancient bony ungual/claw phalanx (menacing + osteologically grounded!)
        pts_r = [
            (Vector((0.0, y0,                0.000)), radius * 1.42, radius * 1.28),
            (Vector((0.0, y0 + span * 0.22,  0.014)), radius * 0.86, radius * 0.78),
            (Vector((0.0, y0 + span * 0.54,  0.012)), radius * 0.74, radius * 0.62),
            (Vector((0.0, y0 + span * 0.82, -0.010)), radius * 0.62, radius * 0.42),  # Subtle ungual tuft flare!
            (Vector((0.0, y1,               -0.036)), radius * 0.28, radius * 0.20),  # Slightly hooked bony claw tip!
        ]
        _add_tube_spline(bm, pts_r, n_ring=14, flute_amp=0.10, flute_freq=4, sq_exp=0.78)
        # Flared proximal base tubercles
        for kx in (-radius * 0.68, radius * 0.68):
            _add_ellipsoid(bm, (kx, y0 + 0.025, 0.005), (radius * 0.78, radius * 0.82, radius * 0.84), subdiv=2)
    else:
        # True hourglass phalanx with slight dorsal arch (+Z) & flared articular ends
        pts_r = [
            (Vector((0.0, y0,                0.000)), radius * 1.44, radius * 1.28),
            (Vector((0.0, y0 + span * 0.24,  0.014)), radius * 0.82, radius * 0.74),
            (Vector((0.0, y0 + span * 0.50,  0.018)), radius * 0.74, radius * 0.68),
            (Vector((0.0, y0 + span * 0.76,  0.012)), radius * 0.84, radius * 0.76),
            (Vector((0.0, y1,                0.000)), radius * 1.32, radius * 1.18),
        ]
        _add_tube_spline(bm, pts_r, n_ring=14, flute_amp=0.11, flute_freq=4, sq_exp=0.78)
        # Flared proximal base tubercles
        for kx in (-radius * 0.68, radius * 0.68):
            _add_ellipsoid(bm, (kx, y0 + 0.024, 0.002), (radius * 0.78, radius * 0.80, radius * 0.84), subdiv=2)
        # Distal Bicondylar Trochlear Pulley Head (twin condyles separated by a central articular groove!)
        for kx in (-radius * 0.66, radius * 0.66):
            _add_ellipsoid(bm, (kx, y1 - 0.014, -0.004), (radius * 0.78, radius * 0.84, radius * 0.88), subdiv=3)

    ob_raw = _make_temp_obj("Phalanx_V5_Raw", bm)
    mr0 = ob_raw.modifiers.new("Remesh_Union", 'REMESH')
    mr0.mode = 'VOXEL'
    mr0.voxel_size = 0.0075
    m_wt = _apply_modifiers_to_mesh(ob_raw, "_phalanx_wt")
    _cleanup_temp_objs([ob_raw])

    ob_tmp = bpy.data.objects.new("Phalanx_V5_Work", m_wt)
    bpy.context.scene.collection.objects.link(ob_tmp)

    # Carve subtle concave proximal articular cup + distal trochlear sagittal groove + palmar flexor trough!
    bm_c = bmesh.new()
    _add_ellipsoid(bm_c, (0.0, y0 - 0.025, 0.0), (radius * 0.95, radius * 0.65, radius * 0.85), subdiv=2)
    if not is_tip:
        # Crisp sagittal trochlea pulley groove between the two distal condyles!
        _add_ellipsoid(bm_c, (0.0, y1 + 0.015, 0.0), (radius * 0.28, radius * 0.85, radius * 1.35), subdiv=2)
    # Subtle concave palmar flexor tendon groove along underside (`-Z`)
    _add_ellipsoid(bm_c, (0.0, y0 + span * 0.50, -radius * 1.08), (radius * 0.65, span * 0.34, radius * 0.52), subdiv=2)
    ob_c = _make_temp_obj("Phalanx_V5_Carve", bm_c)

    mb = ob_tmp.modifiers.new("Bool_Articulation", 'BOOLEAN')
    mb.operation = 'DIFFERENCE'
    mb.object = ob_c
    mb.solver = 'EXACT'

    mr = ob_tmp.modifiers.new("Remesh_Hi", 'REMESH')
    mr.mode = 'VOXEL'
    mr.voxel_size = 0.0070
    ms = ob_tmp.modifiers.new("Smooth_Hi", 'SMOOTH')
    ms.factor = 0.34
    ms.iterations = 2

    mesh = _apply_modifiers_to_mesh(ob_tmp, name)
    _cleanup_temp_objs([ob_tmp, ob_c])

    bake_bone_vertex_attributes(
        mesh,
        macro_tone_fn=lambda pts, nrms: np.clip(0.36 + 0.42 * np_smoothstep(-radius, radius, pts[:, 2]), 0.0, 1.0),
        curvature_scale=30.0,
        diffuse_iters=2,
    )
    return mesh


def create_cinema_skeletron_meshes_v5(prefix="Skeletron"):
    print("    -> Sculpting Independent High-Res Cranium (Open Zygomatic Arches, Sutures, Beveled Sockets)...")
    cranium = build_cinema_cranium_v5(prefix)
    print("    -> Sculpting Independent U-Shaped Mandible (Coronoid + Condyle TMJ, Zero Cut Seam)...")
    mandible, jaw_pivot = build_cinema_mandible_v5(prefix)
    print("    -> Sculpting Complete 24-Tooth Anatomical Dentition (Incisors, Fangs, Premolars, 4-Cusp Molars)...")
    upper_teeth, lower_teeth = build_cinema_dentition_v5(jaw_pivot, prefix=prefix)
    void = build_cranial_void_v5(f"{prefix}_CavityVoid_Mesh")
    print("    -> Sculpting Differentiated UpperArms & Forearms (Interlocking Elbow Trochlea + Wrist Cups)...")
    upper_arm_L = build_cinema_upper_arm_v5(f"{prefix}_UpperArm_L_Mesh", length=2.15, side=1.0)
    upper_arm_R = build_cinema_upper_arm_v5(f"{prefix}_UpperArm_R_Mesh", length=2.15, side=-1.0)
    forearm_L = build_cinema_forearm_v5(f"{prefix}_Forearm_L_Mesh", length=2.15, side=1.0)
    forearm_R = build_cinema_forearm_v5(f"{prefix}_Forearm_R_Mesh", length=2.15, side=-1.0)
    print("    -> Sculpting Museum-Grade Multi-Carpal Hands (8 Faceted Carpals + Concave Carpal Tunnel)...")
    palm_L = build_cinema_multi_carpal_palm_v5(f"{prefix}_Palm_L_Mesh", side=1.0)
    palm_R = build_cinema_multi_carpal_palm_v5(f"{prefix}_Palm_R_Mesh", side=-1.0)
    return {
        'cranium': cranium,
        'mandible': mandible,
        'jaw_pivot': jaw_pivot,
        'upper_teeth': upper_teeth,
        'lower_teeth': lower_teeth,
        'void': void,
        'upper_arm_L': upper_arm_L,
        'upper_arm_R': upper_arm_R,
        'forearm_L': forearm_L,
        'forearm_R': forearm_R,
        'palm_L': palm_L,
        'palm_R': palm_R,
    }


# ==============================================================================
# 4. TERRARIA 2-BONE IK RIG & AI11 / AI12 / EP04 ANIMATION LIBRARY
# ==============================================================================

def _attach_skull_parts(name_prefix, arm_obj, col, meshes, mats, skull_bone="Skull", jaw_bone="Jaw"):
    for obj_name, mdata, mat in [
        (f"{name_prefix}_Cranium", meshes['cranium'], mats['bone']),
        (f"{name_prefix}_UpperTeeth", meshes['upper_teeth'], mats['teeth']),
        (f"{name_prefix}_CavityVoid", meshes['void'], mats['void']),
    ]:
        ob = bpy.data.objects.new(obj_name, mdata)
        col.objects.link(ob)
        assign_obj_material(ob, mat)
        parent_to_bone(ob, arm_obj, skull_bone, mesh_in_armature_space=True)

    for obj_name, mdata, mat in [
        (f"{name_prefix}_Mandible", meshes['mandible'], mats['bone']),
        (f"{name_prefix}_LowerTeeth", meshes['lower_teeth'], mats['teeth']),
    ]:
        ob = bpy.data.objects.new(obj_name, mdata)
        col.objects.link(ob)
        assign_obj_material(ob, mat)
        parent_to_bone(ob, arm_obj, jaw_bone, mesh_in_armature_space=True)


def build_skeletron_boss_ik_v5(name, col, meshes, mats, location=(0.0, 0.0, 6.70), scale=1.0):
    arm_data = bpy.data.armatures.new(f"{name}_Armature")
    arm_data.display_type = 'STICK'
    arm_obj = bpy.data.objects.new(f"{name}_Rig", arm_data)
    col.objects.link(arm_obj)
    arm_obj.location = location
    arm_obj.scale = (scale, scale, scale)

    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode='EDIT')
    eb = arm_data.edit_bones

    b_root = eb.new("Root")
    b_root.head = Vector((0.0, 0.0, 0.0))
    b_root.tail = Vector((0.0, -0.6, 0.0))
    b_root.align_roll(Vector((0.0, 0.0, 1.0)))

    b_skull = eb.new("Skull")
    b_skull.head = Vector((0.0, 0.0, 0.0))
    b_skull.tail = Vector((0.0, -1.0, 0.0))
    b_skull.align_roll(Vector((0.0, 0.0, 1.0)))
    b_skull.parent = b_root

    jp = meshes['jaw_pivot']
    b_jaw = eb.new("Jaw")
    b_jaw.head = jp.copy()
    b_jaw.tail = jp + Vector((0.0, -0.75, 0.0))
    b_jaw.align_roll(Vector((0.0, 0.0, 1.0)))
    b_jaw.parent = b_skull

    # Finger defs aligned to exact MCP knuckle head centers of `build_cinema_multi_carpal_palm_v5`!
    finger_defs = [
        ("Thumb",  -0.47, 0.39, -0.022, -0.25, [0.36, 0.31],       0.056),
        ("Index",  -0.34, 0.62,  0.001, -0.05, [0.42, 0.36, 0.31], 0.052),
        ("Middle", -0.11, 0.66,  0.013,  0.00, [0.46, 0.38, 0.33], 0.055),
        ("Ring",    0.13, 0.64,  0.010,  0.04, [0.44, 0.36, 0.31], 0.052),
        ("Pinky",   0.34, 0.59, -0.002,  0.08, [0.38, 0.32, 0.27], 0.048),
    ]
    finger_meshes = {}

    for side_tag, s in [("L", 1.0), ("R", -1.0)]:
        sh_pos = Vector((s * 1.48,  0.06, -1.35))
        el_pos = Vector((s * 3.05,  0.12, -2.75))
        wr_pos = Vector((s * 2.18, -0.10, -4.65))
        hd_dir = Vector((-s * 0.50, -0.10, -0.86)).normalized()
        hd_tip = wr_pos + hd_dir * 0.85

        b_sh = eb.new(f"Shoulder_{side_tag}")
        b_sh.head = sh_pos
        b_sh.tail = sh_pos + Vector((s * 0.35, 0.0, -0.35))
        b_sh.parent = b_root

        b_ua = eb.new(f"UpperArm_{side_tag}")
        b_ua.head = sh_pos
        b_ua.tail = el_pos
        b_ua.align_roll(Vector((0.0, 1.0, 0.0)))
        b_ua.parent = b_sh

        b_fa = eb.new(f"Forearm_{side_tag}")
        b_fa.head = el_pos
        b_fa.tail = wr_pos
        b_fa.align_roll(Vector((0.0, 1.0, 0.0)))
        b_fa.parent = b_ua
        b_fa.use_connect = True

        b_ik = eb.new(f"Hand_IK_{side_tag}")
        b_ik.head = wr_pos.copy()
        b_ik.tail = wr_pos + Vector((0.0, -0.55, 0.0))
        b_ik.align_roll(Vector((0.0, 0.0, 1.0)))
        b_ik.parent = b_root

        b_pole = eb.new(f"Elbow_Pole_{side_tag}")
        b_pole.head = Vector((s * 6.50, 0.35, -2.75))
        b_pole.tail = Vector((s * 7.00, 0.35, -2.75))
        b_pole.parent = b_root

        b_hd = eb.new(f"Hand_{side_tag}")
        b_hd.head = wr_pos
        b_hd.tail = hd_tip
        b_hd.parent = b_fa
        b_hd.use_connect = True

        y_ax = (b_hd.tail - b_hd.head).normalized()
        desired_dorsal = Vector((s * 0.22, 0.96, -0.15)).normalized()
        z_ax = (desired_dorsal - y_ax * desired_dorsal.dot(y_ax)).normalized()
        b_hd.align_roll(z_ax)
        hmat = b_hd.matrix.copy()

        for fname, bx_f, by, bz, dx_f, lens, rad in finger_defs:
            prev_b = b_hd
            cur_local = Vector((s * bx_f, by, bz))
            dir_local = Vector((s * dx_f, 0.98, -0.10)).normalized()
            for j, flen in enumerate(lens):
                bname = f"{fname}_{side_tag}{j + 1}"
                bf = eb.new(bname)
                curl_dir = (dir_local + Vector((0.0, 0.0, -0.12 * j))).normalized()
                next_local = cur_local + curl_dir * flen
                bf.head = hmat @ cur_local
                bf.tail = hmat @ next_local
                bf.parent = prev_b
                if j > 0:
                    bf.use_connect = True
                bf.align_roll(z_ax)
                prev_b = bf
                cur_local = next_local

                key = (fname, j)
                if key not in finger_meshes:
                    finger_meshes[key] = build_cinema_phalanx_v5(
                        f"Skeletron_{fname}_Seg{j + 1}_Mesh",
                        length=flen,
                        radius=rad * (1.0 - 0.08 * j),
                        is_tip=(j == len(lens) - 1),
                    )

    bpy.ops.object.mode_set(mode='OBJECT')
    for pb in arm_obj.pose.bones:
        pb.rotation_mode = 'XYZ'

    for side_tag, s in [("L", 1.0), ("R", -1.0)]:
        pb_fa = arm_obj.pose.bones[f"Forearm_{side_tag}"]
        ik = pb_fa.constraints.new('IK')
        ik.name = f"Skeletron_Arm_IK_{side_tag}"
        ik.target = arm_obj
        ik.subtarget = f"Hand_IK_{side_tag}"
        ik.pole_target = arm_obj
        ik.pole_subtarget = f"Elbow_Pole_{side_tag}"
        ik.pole_angle = math.radians(0.0 if s > 0 else 180.0)
        ik.chain_count = 2

    _attach_skull_parts(name, arm_obj, col, meshes, mats, skull_bone="Skull", jaw_bone="Jaw")

    for side_tag in ("L", "R"):
        ua_len = arm_data.bones[f"UpperArm_{side_tag}"].length
        ob_ua = bpy.data.objects.new(f"{name}_UpperArm_{side_tag}", meshes[f"upper_arm_{side_tag}"])
        col.objects.link(ob_ua)
        assign_obj_material(ob_ua, mats['bone'])
        parent_to_bone(ob_ua, arm_obj, f"UpperArm_{side_tag}")
        ob_ua.scale = (1.0, ua_len / 2.15, 1.0)

        fa_len = arm_data.bones[f"Forearm_{side_tag}"].length
        ob_fa = bpy.data.objects.new(f"{name}_Forearm_{side_tag}", meshes[f"forearm_{side_tag}"])
        col.objects.link(ob_fa)
        assign_obj_material(ob_fa, mats['bone'])
        parent_to_bone(ob_fa, arm_obj, f"Forearm_{side_tag}")
        ob_fa.scale = (1.0, fa_len / 2.15, 1.0)

        ob_p = bpy.data.objects.new(f"{name}_Palm_{side_tag}", meshes[f"palm_{side_tag}"])
        col.objects.link(ob_p)
        assign_obj_material(ob_p, mats['bone'])
        parent_to_bone(ob_p, arm_obj, f"Hand_{side_tag}")

        for fname, _, _, _, _, lens, _ in finger_defs:
            for j in range(len(lens)):
                bname = f"{fname}_{side_tag}{j + 1}"
                ob_f = bpy.data.objects.new(f"{name}_{bname}", finger_meshes[(fname, j)])
                col.objects.link(ob_f)
                assign_obj_material(ob_f, mats['bone'])
                parent_to_bone(ob_f, arm_obj, bname)

    return arm_obj


def build_dungeon_guardian_v5(name, col, meshes, mats, location=(16.0, 0.0, 2.55), scale=1.0):
    arm_data = bpy.data.armatures.new(f"{name}_Armature")
    arm_data.display_type = 'STICK'
    arm_obj = bpy.data.objects.new(f"{name}_Rig", arm_data)
    col.objects.link(arm_obj)
    arm_obj.location = location
    arm_obj.scale = (scale, scale, scale)

    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode='EDIT')
    eb = arm_data.edit_bones

    b_root = eb.new("Root")
    b_root.head = Vector((0.0, 0.0, 0.0))
    b_root.tail = Vector((0.0, -0.6, 0.0))
    b_root.align_roll(Vector((0.0, 0.0, 1.0)))

    b_spin = eb.new("Spin_Pivot")
    b_spin.head = Vector((0.0, 0.0, 0.0))
    b_spin.tail = Vector((0.0, -0.8, 0.0))
    b_spin.align_roll(Vector((0.0, 0.0, 1.0)))
    b_spin.parent = b_root

    b_skull = eb.new("Skull")
    b_skull.head = Vector((0.0, 0.0, 0.0))
    b_skull.tail = Vector((0.0, -1.0, 0.0))
    b_skull.align_roll(Vector((0.0, 0.0, 1.0)))
    b_skull.parent = b_spin

    jp = meshes['jaw_pivot']
    b_jaw = eb.new("Jaw")
    b_jaw.head = jp.copy()
    b_jaw.tail = jp + Vector((0.0, -0.75, 0.0))
    b_jaw.align_roll(Vector((0.0, 0.0, 1.0)))
    b_jaw.parent = b_skull

    bpy.ops.object.mode_set(mode='OBJECT')
    for pb in arm_obj.pose.bones:
        pb.rotation_mode = 'XYZ'

    _attach_skull_parts(name, arm_obj, col, meshes, mats, skull_bone="Skull", jaw_bone="Jaw")
    return arm_obj


def _kf_bone(arm_obj, bone_name, frame, loc=None, rot_deg=None):
    pb = arm_obj.pose.bones[bone_name]
    if loc is not None:
        pb.location = Vector(loc)
        pb.keyframe_insert(data_path="location", frame=frame)
    if rot_deg is not None:
        pb.rotation_euler = Euler(tuple(math.radians(a) for a in rot_deg), 'XYZ')
        pb.keyframe_insert(data_path="rotation_euler", frame=frame)


def _kf_finger_curl(arm_obj, side_tag, frame, curl_deg, thumb_curl_deg=None):
    if thumb_curl_deg is None:
        thumb_curl_deg = curl_deg * 0.55
    for fname, n_seg in [("Thumb", 2), ("Index", 3), ("Middle", 3), ("Ring", 3), ("Pinky", 3)]:
        ang = thumb_curl_deg if fname == "Thumb" else curl_deg
        for j in range(n_seg):
            bname = f"{fname}_{side_tag}{j + 1}"
            if bname in arm_obj.pose.bones:
                _kf_bone(arm_obj, bname, frame, rot_deg=(ang * (1.0 + 0.14 * j), 0.0, 0.0))


def _reset_pose(arm_obj):
    for pb in arm_obj.pose.bones:
        pb.location = (0.0, 0.0, 0.0)
        pb.rotation_euler = (0.0, 0.0, 0.0)
        pb.scale = (1.0, 1.0, 1.0)


def _world_delta_to_root_local(dx, dy_world, dz):
    return (-dx, -dy_world, dz)


def create_skeletron_idle_hover(arm_obj, action_name="Skeletron_Idle_Hover", f_start=1, f_end=91):
    act = bpy.data.actions.new(action_name)
    act.use_fake_user = True
    arm_obj.animation_data_create()
    arm_obj.animation_data.action = act
    _reset_pose(arm_obj)

    span = f_end - f_start
    for step in range(0, span + 1, 5):
        fr = f_start + step
        ph = 2.0 * math.pi * (step / span)
        hx = 0.40 * math.sin(ph)
        hz = 0.20 * math.sin(ph * 2.0)
        vel_x = 0.40 * math.cos(ph)
        _kf_bone(arm_obj, "Root", fr, loc=_world_delta_to_root_local(hx, 0.0, hz))
        _kf_bone(arm_obj, "Skull", fr, rot_deg=(-3.0, vel_x * 15.0, 0.0))
        _kf_bone(arm_obj, "Jaw", fr, rot_deg=(-(1.5 + 3.0 * (0.5 + 0.5 * math.sin(ph * 2.0))), 0.0, 0.0))
        for st, s in [("L", 1.0), ("R", -1.0)]:
            lag = ph - (0.7 if s > 0 else 1.4)
            _kf_bone(arm_obj, f"Hand_IK_{st}", fr, loc=_world_delta_to_root_local(
                s * 0.24 * math.sin(lag), -0.16 * math.cos(lag), 0.32 * math.sin(lag),
            ))
            _kf_bone(arm_obj, f"Hand_{st}", fr, rot_deg=(7.0 * math.sin(lag), 0.0, 0.0))
            _kf_finger_curl(arm_obj, st, fr, 16.0 + 9.0 * math.sin(lag))
    return act


def create_skeletron_hand_swipe_ai12(arm_obj, action_name="Skeletron_Hand_Swipe_AI12", f_start=1, f_end=101):
    act = bpy.data.actions.new(action_name)
    act.use_fake_user = True
    arm_obj.animation_data_create()
    arm_obj.animation_data.action = act
    _reset_pose(arm_obj)

    keys = [
        (0,   ( 0.00,  0.00,  0.00), (-3,   0,  0),  2, ( 0.00,  0.00,  0.00), 16, ( 0.00,  0.00,  0.00), 16),
        (16,  (-0.30,  0.10,  0.25), (-2,  -8, -8), 11, ( 0.25,  0.15, -0.15), 22, (-1.10,  0.35,  2.55), -14),
        (28,  ( 0.25, -0.15, -0.10), (-7,  10,  8), 22, ( 0.45,  0.25,  0.10), 20, ( 1.95, -1.55,  0.25), 34),
        (42,  ( 0.35,  0.05,  0.20), (-2,   6, 10), 10, ( 1.15,  0.35,  2.65), -14, ( 0.45, -0.40, -0.25), 22),
        (54,  ( 0.30,  0.10,  0.28), (-2,   8, 10), 12, ( 1.25,  0.40,  2.75), -16, (-0.10,  0.05,  0.00), 16),
        (66,  (-0.25, -0.15, -0.10), (-7, -10, -8), 22, (-1.95, -1.55,  0.20), 36, (-0.45,  0.25,  0.10), 20),
        (82,  (-0.15,  0.00,  0.12), (-3,  -4, -3),  7, (-0.40, -0.35, -0.15), 20, (-0.15,  0.10,  0.05), 16),
        (100, ( 0.00,  0.00,  0.00), (-3,   0,  0),  2, ( 0.00,  0.00,  0.00), 16, ( 0.00,  0.00,  0.00), 16),
    ]
    for (off, r_xyz, srot, jopen, hL_xyz, cL, hR_xyz, cR) in keys:
        fr = f_start + off
        _kf_bone(arm_obj, "Root", fr, loc=_world_delta_to_root_local(*r_xyz))
        _kf_bone(arm_obj, "Skull", fr, rot_deg=srot)
        _kf_bone(arm_obj, "Jaw", fr, rot_deg=(-jopen, 0.0, 0.0))
        _kf_bone(arm_obj, "Hand_IK_L", fr, loc=_world_delta_to_root_local(*hL_xyz))
        _kf_bone(arm_obj, "Hand_IK_R", fr, loc=_world_delta_to_root_local(*hR_xyz))
        _kf_finger_curl(arm_obj, "L", fr, cL)
        _kf_finger_curl(arm_obj, "R", fr, cR)
    return act


def create_skeletron_head_spin_ai11(arm_obj, action_name="Skeletron_Head_Spin_AI11", f_start=1, f_end=91):
    act = bpy.data.actions.new(action_name)
    act.use_fake_user = True
    arm_obj.animation_data_create()
    arm_obj.animation_data.action = act
    _reset_pose(arm_obj)

    _kf_bone(arm_obj, "Root", f_start, loc=_world_delta_to_root_local(0.0, 0.0, 0.0))
    _kf_bone(arm_obj, "Skull", f_start, rot_deg=(-3.0, 0.0, 0.0))
    _kf_bone(arm_obj, "Jaw", f_start, rot_deg=(-2.0, 0.0, 0.0))
    _kf_bone(arm_obj, "Hand_IK_L", f_start, loc=_world_delta_to_root_local(0.0, 0.0, 0.0))
    _kf_bone(arm_obj, "Hand_IK_R", f_start, loc=_world_delta_to_root_local(0.0, 0.0, 0.0))
    _kf_finger_curl(arm_obj, "L", f_start, 16.0)
    _kf_finger_curl(arm_obj, "R", f_start, 16.0)

    f_lock = f_start + 10
    _kf_bone(arm_obj, "Root", f_lock, loc=_world_delta_to_root_local(0.0, 0.25, -0.35))
    _kf_bone(arm_obj, "Skull", f_lock, rot_deg=(0.0, 0.0, 0.0))
    _kf_bone(arm_obj, "Jaw", f_lock, rot_deg=(-14.0, 0.0, 0.0))
    _kf_bone(arm_obj, "Hand_IK_L", f_lock, loc=_world_delta_to_root_local(1.10, 0.65, 1.35))
    _kf_bone(arm_obj, "Hand_IK_R", f_lock, loc=_world_delta_to_root_local(-1.10, 0.65, 1.35))
    _kf_finger_curl(arm_obj, "L", f_lock, -8.0)
    _kf_finger_curl(arm_obj, "R", f_lock, -8.0)

    f_sp0 = f_start + 10
    f_sp1 = f_start + 78
    total_spins = 7.0
    n_steps = 17
    for i in range(1, n_steps + 1):
        t = i / n_steps
        fr = int(round(f_sp0 + t * (f_sp1 - f_sp0)))
        lunge_y = 0.25 - 2.60 * math.sin(t * math.pi * 0.85)
        swoop_z = -0.35 - 0.95 * math.sin(t * math.pi * 0.85)
        weave_x = 0.45 * math.sin(t * math.pi * 2.0)
        _kf_bone(arm_obj, "Root", fr, loc=_world_delta_to_root_local(weave_x, lunge_y, swoop_z))
        _kf_bone(arm_obj, "Skull", fr, rot_deg=(0.0, total_spins * 360.0 * t, 0.0))
        _kf_bone(arm_obj, "Jaw", fr, rot_deg=(-14.0, 0.0, 0.0))
        _kf_bone(arm_obj, "Hand_IK_L", fr, loc=_world_delta_to_root_local(1.15, 0.85, 1.40 + 0.15 * math.sin(t * math.pi * 4.0)))
        _kf_bone(arm_obj, "Hand_IK_R", fr, loc=_world_delta_to_root_local(-1.15, 0.85, 1.40 - 0.15 * math.sin(t * math.pi * 4.0)))

    _kf_bone(arm_obj, "Root", f_end, loc=_world_delta_to_root_local(0.0, 0.0, 0.0))
    _kf_bone(arm_obj, "Skull", f_end, rot_deg=(-3.0, total_spins * 360.0, 0.0))
    _kf_bone(arm_obj, "Jaw", f_end, rot_deg=(-2.0, 0.0, 0.0))
    _kf_bone(arm_obj, "Hand_IK_L", f_end, loc=_world_delta_to_root_local(0.0, 0.0, 0.0))
    _kf_bone(arm_obj, "Hand_IK_R", f_end, loc=_world_delta_to_root_local(0.0, 0.0, 0.0))
    _kf_finger_curl(arm_obj, "L", f_end, 16.0)
    _kf_finger_curl(arm_obj, "R", f_end, 16.0)
    return act


def create_skeletron_ep04_gate_press(arm_obj, action_name="Skeletron_EP04_GatePress", f_start=1, f_end=151):
    """
    EP04 Script-Ready Megalophobia Action:
      - Slow heavy colossal hands planting onto ground / gripping dungeon stone doorway
      - Slow menacing head turn toward ordinary witness (shows off 3/4 open zygomatic arches!)
      - Jaw subtly parting with ancient creak, then turning gaze back toward dungeon gate & prying wide!
    """
    act = bpy.data.actions.new(action_name)
    act.use_fake_user = True
    arm_obj.animation_data_create()
    arm_obj.animation_data.action = act
    _reset_pose(arm_obj)

    keys = [
        # (fr, root_xyz, skull_rot, jaw_deg, handL_xyz, curlL, handR_xyz, curlR)
        (  1, (0.00,  0.00,  0.00), ( -6,  0,   0),  2, ( 0.45, -0.35, -0.55),  12, (-0.45, -0.35, -0.55),  12),
        ( 40, (0.00, -0.15, -0.18), (-10, -4,  28),  5, ( 0.55, -0.55, -0.62),  24, (-0.55, -0.55, -0.62),  24),
        ( 75, (0.00, -0.15, -0.12), ( -8, -2,  26),  8, ( 0.55, -0.55, -0.62),  26, (-0.55, -0.55, -0.62),  26),
        (110, (0.00, -0.25, -0.32), (-14,  0,   0),  4, ( 1.05, -0.85,  0.45),  30, (-1.05, -0.85,  0.45),  30),
        (151, (0.00,  0.15, -0.55), (-18,  0,   0),  3, ( 1.45, -0.75,  0.52),  34, (-1.45, -0.75,  0.52),  34),
    ]
    for (fr, r_xyz, srot, jopen, hL_xyz, cL, hR_xyz, cR) in keys:
        _kf_bone(arm_obj, "Root", fr, loc=_world_delta_to_root_local(*r_xyz))
        _kf_bone(arm_obj, "Skull", fr, rot_deg=srot)
        _kf_bone(arm_obj, "Jaw", fr, rot_deg=(-jopen, 0.0, 0.0))
        _kf_bone(arm_obj, "Hand_IK_L", fr, loc=_world_delta_to_root_local(*hL_xyz))
        _kf_bone(arm_obj, "Hand_IK_R", fr, loc=_world_delta_to_root_local(*hR_xyz))
        _kf_finger_curl(arm_obj, "L", fr, cL)
        _kf_finger_curl(arm_obj, "R", fr, cR)
    return act


def create_skeletron_showcase_reel(arm_obj, action_name="Skeletron_Showcase_Reel"):
    act = bpy.data.actions.new(action_name)
    act.use_fake_user = True
    arm_obj.animation_data_create()
    arm_obj.animation_data.action = act
    _reset_pose(arm_obj)

    for fr in range(1, 61, 6):
        ph = 2.0 * math.pi * ((fr - 1) / 59.0)
        hx = 0.38 * math.sin(ph)
        hz = 0.20 * math.sin(ph * 2.0)
        vx = 0.38 * math.cos(ph)
        _kf_bone(arm_obj, "Root", fr, loc=_world_delta_to_root_local(hx, 0.0, hz))
        _kf_bone(arm_obj, "Skull", fr, rot_deg=(-3.0, vx * 15.0, 0.0))
        _kf_bone(arm_obj, "Jaw", fr, rot_deg=(-(1.5 + 3.0 * (0.5 + 0.5 * math.sin(ph * 2.0))), 0.0, 0.0))
        for st, s in [("L", 1.0), ("R", -1.0)]:
            lag = ph - (0.7 if s > 0 else 1.4)
            _kf_bone(arm_obj, f"Hand_IK_{st}", fr, loc=_world_delta_to_root_local(
                s * 0.22 * math.sin(lag), -0.15 * math.cos(lag), 0.30 * math.sin(lag),
            ))
            _kf_finger_curl(arm_obj, st, fr, 16.0 + 9.0 * math.sin(lag))

    swipe_keys = [
        (64,  ( 0.00,  0.00,  0.00), (-3,   0,  0),  2, ( 0.00,  0.00,  0.00), 16, ( 0.00,  0.00,  0.00), 16),
        (78,  (-0.30,  0.10,  0.25), (-2,  -8, -8), 12, ( 0.25,  0.15, -0.15), 22, (-1.15,  0.35,  2.60), -14),
        (90,  ( 0.25, -0.15, -0.10), (-7,  10,  8), 22, ( 0.45,  0.25,  0.10), 20, ( 1.95, -1.60,  0.25), 34),
        (104, ( 0.35,  0.05,  0.22), (-2,   6,  9), 10, ( 1.15,  0.35,  2.65), -14, ( 0.40, -0.35, -0.20), 22),
        (114, ( 0.30,  0.10,  0.28), (-2,   8, 10), 12, ( 1.25,  0.40,  2.75), -16, (-0.10,  0.05,  0.00), 16),
        (126, (-0.25, -0.15, -0.10), (-7, -10, -8), 22, (-1.95, -1.60,  0.20), 36, (-0.45,  0.25,  0.10), 20),
        (142, (-0.12,  0.00,  0.10), (-3,  -4, -3),  7, (-0.30, -0.25, -0.10), 20, (-0.10,  0.08,  0.05), 16),
        (154, ( 0.00,  0.00,  0.00), (-3,   0,  0),  2, ( 0.00,  0.00,  0.00), 16, ( 0.00,  0.00,  0.00), 16),
    ]
    for (fr, r_xyz, srot, jopen, hL_xyz, cL, hR_xyz, cR) in swipe_keys:
        _kf_bone(arm_obj, "Root", fr, loc=_world_delta_to_root_local(*r_xyz))
        _kf_bone(arm_obj, "Skull", fr, rot_deg=srot)
        _kf_bone(arm_obj, "Jaw", fr, rot_deg=(-jopen, 0.0, 0.0))
        _kf_bone(arm_obj, "Hand_IK_L", fr, loc=_world_delta_to_root_local(*hL_xyz))
        _kf_bone(arm_obj, "Hand_IK_R", fr, loc=_world_delta_to_root_local(*hR_xyz))
        _kf_finger_curl(arm_obj, "L", fr, cL)
        _kf_finger_curl(arm_obj, "R", fr, cR)

    _kf_bone(arm_obj, "Root", 162, loc=_world_delta_to_root_local(0.0, 0.25, -0.30))
    _kf_bone(arm_obj, "Skull", 162, rot_deg=(0.0, 0.0, 0.0))
    _kf_bone(arm_obj, "Jaw", 162, rot_deg=(-14.0, 0.0, 0.0))
    _kf_bone(arm_obj, "Hand_IK_L", 162, loc=_world_delta_to_root_local(1.10, 0.65, 1.35))
    _kf_bone(arm_obj, "Hand_IK_R", 162, loc=_world_delta_to_root_local(-1.10, 0.65, 1.35))
    _kf_finger_curl(arm_obj, "L", 162, -8.0)
    _kf_finger_curl(arm_obj, "R", 162, -8.0)

    total_spins = 7.0
    n_sp = 17
    for i in range(1, n_sp + 1):
        t = i / n_sp
        fr = int(round(162 + t * (230 - 162)))
        lunge_y = 0.25 - 2.55 * math.sin(t * math.pi * 0.85)
        swoop_z = -0.30 - 0.90 * math.sin(t * math.pi * 0.85)
        weave_x = 0.42 * math.sin(t * math.pi * 2.0)
        _kf_bone(arm_obj, "Root", fr, loc=_world_delta_to_root_local(weave_x, lunge_y, swoop_z))
        _kf_bone(arm_obj, "Skull", fr, rot_deg=(0.0, total_spins * 360.0 * t, 0.0))
        _kf_bone(arm_obj, "Jaw", fr, rot_deg=(-14.0, 0.0, 0.0))
        _kf_bone(arm_obj, "Hand_IK_L", fr, loc=_world_delta_to_root_local(1.15, 0.85, 1.40 + 0.14 * math.sin(t * math.pi * 4.0)))
        _kf_bone(arm_obj, "Hand_IK_R", fr, loc=_world_delta_to_root_local(-1.15, 0.85, 1.40 - 0.14 * math.sin(t * math.pi * 4.0)))

    _kf_bone(arm_obj, "Root", 240, loc=_world_delta_to_root_local(0.0, 0.0, 0.0))
    _kf_bone(arm_obj, "Skull", 240, rot_deg=(-3.0, total_spins * 360.0, 0.0))
    _kf_bone(arm_obj, "Jaw", 240, rot_deg=(-1.5, 0.0, 0.0))
    _kf_bone(arm_obj, "Hand_IK_L", 240, loc=_world_delta_to_root_local(0.0, 0.0, 0.0))
    _kf_bone(arm_obj, "Hand_IK_R", 240, loc=_world_delta_to_root_local(0.0, 0.0, 0.0))
    _kf_finger_curl(arm_obj, "L", 240, 16.0)
    _kf_finger_curl(arm_obj, "R", 240, 16.0)
    return act


def create_dungeon_guardian_spin(arm_obj, action_name="DungeonGuardian_Spin_Pursuit", f_start=1, f_end=241):
    act = bpy.data.actions.new(action_name)
    act.use_fake_user = True
    arm_obj.animation_data_create()
    arm_obj.animation_data.action = act
    _reset_pose(arm_obj)

    span = f_end - f_start
    total_rot = 360.0 * 28.0
    for step in range(0, span + 1, 4):
        fr = f_start + step
        t = step / span
        ph = 2.0 * math.pi * t * 4.0
        _kf_bone(arm_obj, "Root", fr, loc=_world_delta_to_root_local(
            0.18 * math.sin(ph), -0.85 * math.sin(ph), 0.16 * math.cos(ph),
        ))
        _kf_bone(arm_obj, "Spin_Pivot", fr, rot_deg=(0.0, total_rot * t, 0.0))
        _kf_bone(arm_obj, "Jaw", fr, rot_deg=(-6.0, 0.0, 0.0))
    return act


# ==============================================================================
# 5. DRAMATIC CINEMA RAKING-LIGHT STUDIO, CAMERAS & MAIN BUILD
# ==============================================================================

def build_studio_stage(scene, col_st):
    world = bpy.data.worlds.new("Skeletron_StudioWorld")
    scene.world = world
    bg = next((n for n in world.node_tree.nodes if n.type == 'BACKGROUND'), None)
    if bg:
        bg.inputs[0].default_value = hex_rgba("#090D15")
        bg.inputs[1].default_value = 0.30

    bpy.ops.mesh.primitive_plane_add(size=140.0, location=(0.0, 0.0, 0.0))
    fl = bpy.context.active_object
    fl.name = "Studio_DungeonSlate_Floor"
    for c in list(fl.users_collection):
        c.objects.unlink(fl)
    col_st.objects.link(fl)
    fmat = bpy.data.materials.new("Studio_DungeonSlate_Mat")
    fbsdf = get_bsdf(fmat.node_tree)
    fbsdf.inputs['Base Color'].default_value = hex_rgba("#0F141E")
    fbsdf.inputs['Roughness'].default_value = 0.72
    fl.data.materials.append(fmat)

    def add_area(name, loc, rot_deg, energy, size=4.0, color=(1.0, 1.0, 1.0)):
        ld = bpy.data.lights.new(name, type='AREA')
        ld.shape = 'DISK'
        ld.size = size
        ld.energy = energy
        ld.color = color
        lo = bpy.data.objects.new(name, ld)
        col_st.objects.link(lo)
        lo.location = loc
        lo.rotation_euler = tuple(math.radians(a) for a in rot_deg)
        return lo

    # Dramatic museum/cinema raking-key + cool moonlight fill + razor backlight rim (illuminates zygomatic tunnels!)
    add_area("Key_RakingSun_Bay1",  (-6.2, -7.2, 8.6), (48, 0, -40), 1750.0, 3.2, (1.00, 0.94, 0.83))
    add_area("Fill_DungeonBlue_B1", ( 6.4, -5.6, 4.2), (66, 0,  48),  380.0, 5.5, (0.48, 0.68, 1.00))
    add_area("Rim_CrispBack_Bay1",  ( 0.0,  7.2, 7.8), (52, 0, 180), 2300.0, 5.0, (0.80, 0.91, 1.00))
    add_area("Under_Bounce_Bay1",   ( 0.0, -4.2, 0.6), (115, 0,  0),  170.0, 4.5, (0.65, 0.74, 0.88))

    add_area("Key_RakingSun_Bay2",  (12.6, -5.0, 5.4), (48, 0, -36), 1100.0, 2.4, (1.00, 0.92, 0.82))
    add_area("Fill_Cool_Bay2",      (19.0, -4.4, 2.4), (68, 0,  46),  250.0, 3.6, (0.52, 0.72, 1.00))
    add_area("Rim_Dungeon_Bay2",    (16.0,  4.8, 4.2), (58, 0, 180), 1550.0, 3.6, (0.84, 0.93, 1.00))

    add_area("Key_Macro_Bay3",      (-18.8, -3.5, 4.4), (48, 0, -40), 820.0, 2.0, (1.00, 0.95, 0.84))
    add_area("Fill_Macro_Bay3",     (-13.2, -3.0, 2.4), (70, 0,  44), 210.0, 3.0, (0.52, 0.74, 1.00))
    add_area("Rim_Macro_Bay3",      (-16.0,  3.6, 3.8), (56, 0, 180), 1150.0, 2.8, (0.84, 0.94, 1.00))

    def add_cam(name, loc, tgt, lens=45.0):
        cd = bpy.data.cameras.new(name)
        cd.lens = lens
        cd.clip_end = 250.0
        co = bpy.data.objects.new(name, cd)
        col_st.objects.link(co)
        co.location = loc
        co.rotation_euler = (Vector(tgt) - co.location).to_track_quat('-Z', 'Y').to_euler()
        return co

    cam_hero = add_cam("Cam_01_Skeletron_Hero",       ( 0.0, -16.5, 3.90), ( 0.0,  0.0, 3.90), lens=35.0)
    cam_dual = add_cam("Cam_02_Dual_Overview",        ( 7.0, -23.5, 4.00), ( 7.0,  0.0, 3.55), lens=34.0)
    cam_dg   = add_cam("Cam_03_DungeonGuardian_Spin", (16.0,  -6.2, 2.55), (16.0,  0.0, 2.45), lens=45.0)
    cam_hand = add_cam("Cam_04_Hand_Arm_Macro",       ( 2.2,  -4.6, 2.15), ( 2.10,-0.1, 1.95), lens=46.0)

    turntable_pivot = bpy.data.objects.new("Skull_Turntable_Pivot", None)
    turntable_pivot.location = (-16.0, 0.0, 2.45)
    col_st.objects.link(turntable_pivot)

    cd_t = bpy.data.cameras.new("Cam_05_Skull_Turntable")
    cd_t.lens = 50.0
    cd_t.clip_end = 250.0
    cam_turn = bpy.data.objects.new("Cam_05_Skull_Turntable", cd_t)
    col_st.objects.link(cam_turn)
    cam_turn.parent = turntable_pivot
    cam_turn.location = (0.0, -6.10, 0.06)
    cam_turn.rotation_euler = (Vector((0.0, 0.0, 0.0)) - cam_turn.location).to_track_quat('-Z', 'Y').to_euler()

    turntable_pivot.rotation_mode = 'XYZ'
    for fr, deg in [(1, 0.0), (31, 90.0), (61, 180.0), (91, 270.0), (121, 360.0)]:
        turntable_pivot.rotation_euler = (0.0, 0.0, math.radians(deg))
        turntable_pivot.keyframe_insert(data_path="rotation_euler", frame=fr)

    return [cam_hero, cam_dual, cam_dg, cam_hand, cam_turn]


def configure_ui():
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == 'VIEW_3D':
                for sp in area.spaces:
                    if sp.type == 'VIEW_3D':
                        sp.shading.type = 'MATERIAL'
                        sp.overlay.show_relationship_lines = False


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    skip_render = ("--no-render" in argv)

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
    scene.frame_end = 240
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1080
    scene.view_settings.view_transform = 'AgX'
    try:
        scene.view_settings.look = 'AgX - Medium High Contrast'
    except Exception:
        pass

    print("[1/5] Sculpting Cinema V5.0 Skeletron (Independent Cranium + U-Mandible, Open Zygomatic Arches, 24 Teeth, Interlocking Joints, Baked Curvature)...")
    meshes = create_cinema_skeletron_meshes_v5("Skeletron")
    mats = build_cinema_bone_materials_v5("Skeletron")

    col_sk = bpy.data.collections.new("01_Skeletron_IK_Master")
    col_dg = bpy.data.collections.new("02_DungeonGuardian_Rig")
    col_tu = bpy.data.collections.new("03_Skull_Turntable_Inspection")
    col_st = bpy.data.collections.new("04_Studio_Stage_And_Cameras")
    for c in (col_sk, col_dg, col_tu, col_st):
        scene.collection.children.link(c)

    print("[2/5] Building 3-Bay Terraria 2-Bone IK Rigs...")
    sk_rig = build_skeletron_boss_ik_v5("Skeletron", col_sk, meshes, mats, location=(0.0, 0.0, 6.70), scale=1.0)
    dg_rig = build_dungeon_guardian_v5("DungeonGuardian", col_dg, meshes, mats, location=(16.0, 0.0, 2.55), scale=1.0)
    tu_rig = build_dungeon_guardian_v5("SkullInspect", col_tu, meshes, mats, location=(-16.0, 0.0, 2.45), scale=1.0)

    print("[3/5] Generating Terraria AI11/AI12 & EP04 GatePress Actions...")
    create_skeletron_idle_hover(sk_rig, "Skeletron_Idle_Hover", 1, 91)
    create_skeletron_hand_swipe_ai12(sk_rig, "Skeletron_Hand_Swipe_AI12", 1, 101)
    create_skeletron_head_spin_ai11(sk_rig, "Skeletron_Head_Spin_AI11", 1, 91)
    create_skeletron_ep04_gate_press(sk_rig, "Skeletron_EP04_GatePress", 1, 151)
    act_reel = create_skeletron_showcase_reel(sk_rig, "Skeletron_Showcase_Reel")
    sk_rig.animation_data.action = act_reel

    act_dg = create_dungeon_guardian_spin(dg_rig, "DungeonGuardian_Spin_Pursuit", 1, 241)
    dg_rig.animation_data.action = act_dg

    print("[4/5] Building 3-Bay raking-light cinema studio & cameras...")
    cams = build_studio_stage(scene, col_st)
    scene.camera = cams[0]
    configure_ui()

    scene.frame_set(1)
    bpy.ops.wm.save_as_mainfile(filepath=OUT_SHOWCASE_BLEND, compress=True)
    print(f"[SAVED V5.0 CINEMA SKELETRON SHOWCASE BLEND] {OUT_SHOWCASE_BLEND}")

    if not skip_render:
        print("[5/5] Rendering V5.0 macro & action QA stills...")
        scene.render.resolution_x = 960
        scene.render.resolution_y = 540
        if hasattr(scene.eevee, "taa_render_samples"):
            scene.eevee.taa_render_samples = 24

        still_shots = [
            (cams[0], 1,   "v5_01_skeletron_idle.png"),
            (cams[0], 78,  "v5_02_skeletron_windup.png"),
            (cams[0], 90,  "v5_03_skeletron_swipe.png"),
            (cams[0], 188, "v5_04_skeletron_spin.png"),
            (cams[2], 12,  "v5_05_dungeon_guardian.png"),
            (cams[3], 1,   "v5_06_hand_arm_macro.png"),
            (cams[4], 1,   "v5_07_skull_front.png"),
            (cams[4], 16,  "v5_08_skull_side34.png"),
        ]
        for cam, fr, fname in still_shots:
            scene.camera = cam
            scene.frame_set(fr)
            out_p = os.path.join(PREVIEW_DIR, fname)
            scene.render.filepath = out_p
            bpy.ops.render.render(write_still=True)
            print(f"  Rendered: {out_p}")

    scene.camera = cams[0]
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1080
    if hasattr(scene.eevee, "taa_render_samples"):
        scene.eevee.taa_render_samples = 32
    scene.frame_set(1)
    bpy.ops.wm.save_as_mainfile(filepath=OUT_SHOWCASE_BLEND, compress=True)
    print("\nSKELETRON & DUNGEON GUARDIAN V5.0 (CINEMA ANATOMICAL SCULPT + BAKED CURVATURE) COMPLETE!")


if __name__ == "__main__":
    main()
