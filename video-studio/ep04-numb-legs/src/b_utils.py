"""Blender 5.3 shared utilities: PBR vinyl/clay shaders, beveled primitives, lighting, compositor."""
import math
import bpy
import bmesh
from mathutils import Vector, Euler


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def ensure_collection(name, parent=None):
    if name in bpy.data.collections:
        return bpy.data.collections[name]
    col = bpy.data.collections.new(name)
    if parent is None:
        bpy.context.scene.collection.children.link(col)
    else:
        parent.children.link(col)
    return col


def link_obj(obj, col=None):
    target = col or bpy.context.scene.collection
    if obj.name not in target.objects:
        target.objects.link(obj)
    return obj


def hex_to_rgba(hex_str, alpha=1.0):
    s = hex_str.lstrip('#')
    r = int(s[0:2], 16) / 255.0
    g = int(s[2:4], 16) / 255.0
    b = int(s[4:6], 16) / 255.0
    # sRGB to linear
    def lin(c):
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return (lin(r), lin(g), lin(b), alpha)


def make_mat(
    name,
    color='#cccccc',
    roughness=0.45,
    metallic=0.0,
    coat=0.0,
    coat_roughness=0.15,
    sss=0.0,
    emission=None,
    emission_strength=0.0,
    alpha=1.0,
    specular=0.5,
    reuse=True,
):
    if reuse and name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name=name)
    nt = mat.node_tree
    bsdf = nt.nodes.get('Principled BSDF')
    rgba = hex_to_rgba(color, 1.0) if isinstance(color, str) else color
    bsdf.inputs['Base Color'].default_value = rgba
    bsdf.inputs['Roughness'].default_value = roughness
    bsdf.inputs['Metallic'].default_value = metallic
    if 'Specular IOR Level' in bsdf.inputs:
        bsdf.inputs['Specular IOR Level'].default_value = specular
    if 'Coat Weight' in bsdf.inputs and coat > 0.0:
        bsdf.inputs['Coat Weight'].default_value = coat
        bsdf.inputs['Coat Roughness'].default_value = coat_roughness
    if 'Subsurface Weight' in bsdf.inputs and sss > 0.0:
        bsdf.inputs['Subsurface Weight'].default_value = sss
        if 'Subsurface Scale' in bsdf.inputs:
            bsdf.inputs['Subsurface Scale'].default_value = 0.025
    if emission is not None and emission_strength > 0.0:
        em_rgba = hex_to_rgba(emission, 1.0) if isinstance(emission, str) else emission
        bsdf.inputs['Emission Color'].default_value = em_rgba
        bsdf.inputs['Emission Strength'].default_value = emission_strength
    if alpha < 0.999:
        bsdf.inputs['Alpha'].default_value = alpha
        if hasattr(mat, 'surface_render_method'):
            mat.surface_render_method = 'BLENDED'
    return mat


def set_smooth(obj):
    if obj.type == 'MESH' and obj.data.polygons:
        obj.data.polygons.foreach_set('use_smooth', [True] * len(obj.data.polygons))
        obj.data.update()


def make_empty(name, loc=(0, 0, 0), rot=(0, 0, 0), parent=None, col=None):
    emp = bpy.data.objects.new(name, None)
    emp.empty_display_size = 0.08
    emp.location = loc
    emp.rotation_mode = 'XYZ'
    emp.rotation_euler = rot
    link_obj(emp, col)
    if parent is not None:
        emp.parent = parent
    return emp


def make_rbox(
    name,
    size=(1, 1, 1),
    bevel=0.06,
    segments=3,
    loc=(0, 0, 0),
    rot=(0, 0, 0),
    mat=None,
    parent=None,
    col=None,
    subsurf=0,
    taper_top=1.0,
    taper_bot=1.0,
):
    """Create a clean beveled box (optionally tapered top/bottom for designer vinyl shapes)."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    sx, sy, sz = size
    for v in bm.verts:
        k = taper_top if v.co.z > 0 else taper_bot
        v.co.x *= sx * k
        v.co.y *= sy * k
        v.co.z *= sz
    max_b = min(sx * min(taper_top, taper_bot), sy * min(taper_top, taper_bot), sz) * 0.46
    bev = min(bevel, max_b)
    if bev > 0.0005:
        bmesh.ops.bevel(
            bm,
            geom=list(bm.edges),
            offset=bev,
            offset_type='OFFSET',
            segments=segments,
            profile=0.52,
            affect='EDGES',
            clamp_overlap=True,
        )
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc
    obj.rotation_mode = 'XYZ'
    obj.rotation_euler = rot
    if mat:
        obj.data.materials.append(mat)
    set_smooth(obj)
    if subsurf > 0:
        mod = obj.modifiers.new('Subsurf', 'SUBSURF')
        mod.levels = subsurf
        mod.render_levels = subsurf
    link_obj(obj, col)
    if parent is not None:
        obj.parent = parent
    return obj


def make_sphere(
    name,
    radius=0.5,
    scale=(1, 1, 1),
    segments=20,
    rings=14,
    loc=(0, 0, 0),
    rot=(0, 0, 0),
    mat=None,
    parent=None,
    col=None,
):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=segments, v_segments=rings, radius=radius)
    for v in bm.verts:
        v.co.x *= scale[0]
        v.co.y *= scale[1]
        v.co.z *= scale[2]
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc
    obj.rotation_mode = 'XYZ'
    obj.rotation_euler = rot
    if mat:
        obj.data.materials.append(mat)
    set_smooth(obj)
    link_obj(obj, col)
    if parent is not None:
        obj.parent = parent
    return obj


def make_capsule(
    name,
    radius=0.1,
    length=0.4,
    scale=(1, 1, 1),
    segments=16,
    loc=(0, 0, 0),
    rot=(0, 0, 0),
    mat=None,
    parent=None,
    col=None,
):
    """Smooth Z-aligned capsule centered at origin (total height = length + 2*radius)."""
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=segments, v_segments=12, radius=radius)
    half = length * 0.5
    for v in bm.verts:
        if v.co.z > 0.0001:
            v.co.z += half
        elif v.co.z < -0.0001:
            v.co.z -= half
        v.co.x *= scale[0]
        v.co.y *= scale[1]
        v.co.z *= scale[2]
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc
    obj.rotation_mode = 'XYZ'
    obj.rotation_euler = rot
    if mat:
        obj.data.materials.append(mat)
    set_smooth(obj)
    link_obj(obj, col)
    if parent is not None:
        obj.parent = parent
    return obj


def make_cylinder(
    name,
    r1=0.1,
    r2=0.1,
    depth=0.5,
    segments=16,
    bevel=0.0,
    loc=(0, 0, 0),
    rot=(0, 0, 0),
    mat=None,
    parent=None,
    col=None,
    smooth=True,
):
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=segments,
        radius1=r1,
        radius2=r2,
        depth=depth,
    )
    if bevel > 0.0005:
        cap_edges = [e for e in bm.edges if abs(e.verts[0].co.z - e.verts[1].co.z) < 1e-4]
        if cap_edges:
            bmesh.ops.bevel(bm, geom=cap_edges, offset=bevel, segments=2, affect='EDGES', clamp_overlap=True)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc
    obj.rotation_mode = 'XYZ'
    obj.rotation_euler = rot
    if mat:
        obj.data.materials.append(mat)
    if smooth:
        set_smooth(obj)
    link_obj(obj, col)
    if parent is not None:
        obj.parent = parent
    return obj


def make_torus_arc(
    name,
    major_r=0.2,
    minor_r=0.025,
    arc_start=-math.pi * 0.6,
    arc_end=math.pi * 0.6,
    major_seg=24,
    minor_seg=10,
    loc=(0, 0, 0),
    rot=(0, 0, 0),
    mat=None,
    parent=None,
    col=None,
):
    """Create a smooth partial torus tube in the XY plane."""
    bm = bmesh.new()
    rings = []
    for i in range(major_seg + 1):
        a = arc_start + (arc_end - arc_start) * (i / major_seg)
        ca, sa = math.cos(a), math.sin(a)
        center = Vector((ca * major_r, sa * major_r, 0.0))
        rad_dir = Vector((ca, sa, 0.0))
        up_dir = Vector((0.0, 0.0, 1.0))
        ring = []
        for j in range(minor_seg):
            b = 2.0 * math.pi * (j / minor_seg)
            p = center + (rad_dir * math.cos(b) + up_dir * math.sin(b)) * minor_r
            ring.append(bm.verts.new(p))
        rings.append(ring)
    for i in range(major_seg):
        r0, r1 = rings[i], rings[i + 1]
        for j in range(minor_seg):
            jn = (j + 1) % minor_seg
            bm.faces.new((r0[j], r1[j], r1[jn], r0[jn]))
    # cap ends
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc
    obj.rotation_mode = 'XYZ'
    obj.rotation_euler = rot
    if mat:
        obj.data.materials.append(mat)
    set_smooth(obj)
    link_obj(obj, col)
    if parent is not None:
        obj.parent = parent
    return obj


def configure_eevee_studio(
    scene,
    res_x=1080,
    res_y=1920,
    fps=30,
    samples=16,
    motion_blur=True,
    shutter=0.45,
    bloom_strength=0.18,
    bloom_threshold=1.15,
    raytracing=True,
):
    scene.render.engine = 'BLENDER_EEVEE'
    scene.render.resolution_x = res_x
    scene.render.resolution_y = res_y
    scene.render.resolution_percentage = 100
    scene.render.fps = fps
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGB'

    scene.eevee.taa_render_samples = samples
    scene.eevee.use_shadows = True
    scene.eevee.shadow_ray_count = 2
    scene.eevee.shadow_step_count = 6
    if hasattr(scene.eevee, 'use_raytracing'):
        scene.eevee.use_raytracing = raytracing
    if hasattr(scene.eevee, 'use_fast_gi'):
        scene.eevee.use_fast_gi = raytracing
    if hasattr(scene.eevee, 'use_bokeh_jittered'):
        scene.eevee.use_bokeh_jittered = False

    scene.render.use_motion_blur = motion_blur
    scene.render.motion_blur_shutter = shutter
    scene.render.motion_blur_position = 'START'

    # AgX / Filmic color management fallback
    vt_items = [i.identifier for i in scene.view_settings.bl_rna.properties['view_transform'].enum_items]
    for pref in ('AgX', 'Filmic', 'Standard'):
        if pref in vt_items:
            scene.view_settings.view_transform = pref
            break
    look_items = [i.identifier for i in scene.view_settings.bl_rna.properties['look'].enum_items]
    for pref in ('AgX - Medium High Contrast', 'Medium High Contrast', 'None'):
        if pref in look_items:
            scene.view_settings.look = pref
            break
    scene.view_settings.exposure = 0.05

    # Compositor Glare (Bloom) for Blender 5.3
    if bloom_strength > 0.0:
        ng = bpy.data.node_groups.new('StudioComp', 'CompositorNodeTree')
        ng.interface.new_socket(name='Image', in_out='OUTPUT', socket_type='NodeSocketColor')
        scene.compositing_node_group = ng
        rl = ng.nodes.new('CompositorNodeRLayers')
        gl = ng.nodes.new('CompositorNodeGlare')
        gl.inputs['Type'].default_value = 'Bloom'
        gl.inputs['Threshold'].default_value = bloom_threshold
        gl.inputs['Strength'].default_value = bloom_strength
        if 'Size' in gl.inputs:
            gl.inputs['Size'].default_value = 0.65
        out = ng.nodes.new('NodeGroupOutput')
        ng.links.new(rl.outputs['Image'], gl.inputs['Image'])
        ng.links.new(gl.outputs['Image'], out.inputs['Image'])


def set_world_bg(scene, color='#0f172a', strength=0.45):
    world = scene.world or bpy.data.worlds.new('World')
    scene.world = world
    nt = world.node_tree
    bg = nt.nodes.get('Background')
    if bg:
        bg.inputs['Color'].default_value = hex_to_rgba(color, 1.0)
        bg.inputs['Strength'].default_value = strength


def add_light(name, kind='AREA', energy=120.0, color='#ffffff', loc=(0, 0, 5), rot=(0, 0, 0), size=2.0, col=None):
    ld = bpy.data.lights.new(name, type=kind)
    ld.energy = energy
    rgba = hex_to_rgba(color, 1.0)
    ld.color = (rgba[0], rgba[1], rgba[2])
    if kind == 'AREA':
        ld.size = size
    elif kind == 'POINT':
        ld.shadow_soft_size = size
    elif kind == 'SUN':
        ld.angle = math.radians(size)
    obj = bpy.data.objects.new(name, ld)
    obj.location = loc
    obj.rotation_mode = 'XYZ'
    obj.rotation_euler = rot
    link_obj(obj, col)
    return obj


def aim_object_at(obj, target_vec):
    direction = Vector(target_vec) - obj.location
    rot_quat = direction.to_track_quat('-Z', 'Y')
    obj.rotation_mode = 'XYZ'
    obj.rotation_euler = rot_quat.to_euler('XYZ')


def make_camera(name='MainCam', lens=42.0, fstop=2.4, dof=True, col=None):
    cd = bpy.data.cameras.new(name)
    cd.lens = lens
    cd.clip_start = 0.02
    cd.clip_end = 50000.0
    cd.dof.use_dof = dof
    cd.dof.aperture_fstop = fstop
    cam = bpy.data.objects.new(name, cd)
    cam.rotation_mode = 'XYZ'
    link_obj(cam, col)
    return cam


def key_transform(obj, frame, loc=None, rot=None, scale=None, interp='BEZIER'):
    if loc is not None:
        obj.location = loc
        obj.keyframe_insert('location', frame=frame)
    if rot is not None:
        if obj.rotation_mode not in ('XYZ', 'XZY', 'YXZ', 'YZX', 'ZXY', 'ZYX'):
            obj.rotation_mode = 'XYZ'
        obj.rotation_euler = rot
        obj.keyframe_insert('rotation_euler', frame=frame)
    if scale is not None:
        obj.scale = scale if isinstance(scale, (tuple, list)) else (scale, scale, scale)
        obj.keyframe_insert('scale', frame=frame)


def key_visible(obj, frame, visible):
    obj.hide_render = not visible
    obj.hide_viewport = not visible
    obj.keyframe_insert('hide_render', frame=frame)
    obj.keyframe_insert('hide_viewport', frame=frame)
