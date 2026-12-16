#!/usr/bin/env python3
"""
EP03 Shot 01 — Cinema Camera Damping & Left-Right-Up Headlamp Search Polish (100% Idempotent)
Target: `episodes/terraria-archive-03-boc/shots/shot01_sprint_hearts_reveal.blend`

Rebuilds all 5 sub-cut cameras cleanly from canonical Shot 01 path geometry (zero double-smoothing on re-runs)
using physically-based Second-Order Spring-Damper inertia (x'' = w^2*(u - x) - 2*zeta*w*x') + gimbal-free
spherical look-at & local-Z roll kinematics:
  1. `CAM_S01a_Sprint_Turn` (F1..75):
     - Spring-damped sprint footsteps (asymmetric gravity heel-strike dip + elastic knee rebound)
     - Natural anticipatory yaw lead + centrifugal roll banking (-6.0 deg) leaning into right T-turn.
  2. `CAM_S01b_CrimeScene_3rdHeart` (F76..113):
     - F76..84: Real forward braking momentum + knee dip locking squarely onto Lao Zhao's lit yellow hard hat.
     - F85..98: Frantic spring-damped search glance LEFT (+38 deg yaw, +12 deg pitch) sweeping headlamp across left cavern.
     - F99..113: Whip-glance RIGHT (-38 deg yaw, +14 deg pitch) sweeping dark right abyss wing — nobody there!
  3. `CAM_S01c_LookUp_20Eyes` (F114..148):
     - F114..116: Center snap-back + crisp 2-frame downward anticipation dip.
     - F116..126: Explosive human whip-tilt UPWARD toward the 8.2m vault with authentic neck overshoot (+3.5 deg),
       startled head cant, and terrified lean-back recoil.
     - F126..148: Heavy under-damped spring settle onto the 20 staring eyes & Phase 1 Brain + alive micro-breath.
  4. `CAM_S01d_BossCard_Freeze` (F149..181):
     - Heavy exponential ease-out cinema bullet-time speed-ramp + damped 26mm -> 29.5mm push-in.
  5. `CAM_S01e_Lunge_Handoff` (F182..186):
     - Spring-damped shock recoil & roll jolt as Creepers lunge into Shot 02.

Also syncs Timeline Marker `S01c`, camera `hide_viewport`, `Active_ShotCamera_Follow` constraint gating,
vault rim light, scanner drop, and all 40 Creeper `TRACK_TO` eye-tracking constraints cleanly to F114!
"""

import math
import os
import sys
import bpy
from mathutils import Euler, Quaternion, Vector

SRC_DIR = os.path.dirname(os.path.abspath(__file__))
EP_DIR = os.path.dirname(SRC_DIR)
SHOT01_BLEND = os.path.join(EP_DIR, "shots", "shot01_sprint_hearts_reveal.blend")
PREVIEW_DIR = os.path.join(EP_DIR, "previews")


def lerp(a, b, t):
    return a + (b - a) * t


def smoothstep(e0, e1, x):
    t = max(0.0, min(1.0, (x - e0) / max(1e-6, e1 - e0)))
    return t * t * (3.0 - 2.0 * t)


def eval_catmull_path(keys, fr):
    """Smooth piecewise Catmull-Rom interpolation over (frame, (x, y, z)) keyframes."""
    if fr <= keys[0][0]:
        return Vector(keys[0][1])
    if fr >= keys[-1][0]:
        return Vector(keys[-1][1])
    for i in range(len(keys) - 1):
        f0, p0 = keys[i]
        f1, p1 = keys[i + 1]
        if f0 <= fr <= f1:
            t = (fr - f0) / float(f1 - f0)
            pm1 = keys[max(0, i - 1)][1]
            p2 = keys[min(len(keys) - 1, i + 2)][1]
            t2, t3 = t * t, t * t * t
            out = []
            for k in range(3):
                v = 0.5 * (
                    (2.0 * p0[k])
                    + (-pm1[k] + p1[k]) * t
                    + (2.0 * pm1[k] - 5.0 * p0[k] + 4.0 * p1[k] - p2[k]) * t2
                    + (-pm1[k] + 3.0 * p0[k] - 3.0 * p1[k] + p2[k]) * t3
                )
                out.append(v)
            return Vector(out)
    return Vector(keys[-1][1])


def spring_damper_1d(targets, dt=1.0 / 30.0, freq_hz=2.8, zeta=0.76, init_val=None, init_vel=0.0):
    """
    Physically-based 2nd-order spring-damper integrator (sub-stepped 4x per frame):
      x'' = w^2 * (target - x) - 2 * zeta * w * x'
    """
    if not targets:
        return []
    w = 2.0 * math.pi * freq_hz
    x = targets[0] if init_val is None else init_val
    v = init_vel
    sub = 4
    h = dt / sub
    out = []
    for u in targets:
        for _ in range(sub):
            a = (w * w) * (u - x) - (2.0 * zeta * w) * v
            v += a * h
            x += v * h
        out.append(x)
    return out


def spring_damper_vec3(vecs, dt=1.0 / 30.0, freq_hz=2.8, zeta=0.76, init_vec=None, init_vel=None):
    iv = vecs[0] if init_vec is None else init_vec
    ivel = Vector((0.0, 0.0, 0.0)) if init_vel is None else init_vel
    xs = spring_damper_1d([p.x for p in vecs], dt, freq_hz, zeta, iv.x, ivel.x)
    ys = spring_damper_1d([p.y for p in vecs], dt, freq_hz, zeta, iv.y, ivel.y)
    zs = spring_damper_1d([p.z for p in vecs], dt, freq_hz, zeta, iv.z, ivel.z)
    return [Vector((x, y, z)) for x, y, z in zip(xs, ys, zs)]


def iter_action_fcurves(act):
    if not act:
        return
    if hasattr(act, "layers") and act.layers:
        for layer in act.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:
                    for fc in bag.fcurves:
                        yield fc
    elif hasattr(act, "fcurves"):
        for fc in act.fcurves:
            yield fc


def clear_fcurves(db, data_paths):
    ad = db.animation_data
    if not ad or not ad.action:
        return
    act = ad.action
    if hasattr(act, "layers") and act.layers:
        for layer in act.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:
                    for fc in list(bag.fcurves):
                        if fc.data_path in data_paths:
                            bag.fcurves.remove(fc)
    elif hasattr(act, "fcurves"):
        for fc in list(act.fcurves):
            if fc.data_path in data_paths:
                act.fcurves.remove(fc)


def set_const_fcurve_keys(db, data_path, frame_vals):
    clear_fcurves(db, (data_path,))
    for fr, val in frame_vals:
        setattr(db, data_path, val)
        db.keyframe_insert(data_path=data_path, frame=fr)
    if db.animation_data and db.animation_data.action:
        for fc in iter_action_fcurves(db.animation_data.action):
            if fc.data_path == data_path:
                for kp in fc.keyframe_points:
                    kp.interpolation = 'CONSTANT'
                fc.update()


def set_constraint_const_keys(obj, con_name, frame_vals):
    con = obj.constraints.get(con_name)
    if con is None:
        return
    dp = f'constraints["{con_name}"].influence'
    clear_fcurves(obj, (dp,))
    for fr, val in frame_vals:
        con.influence = float(val)
        obj.keyframe_insert(data_path=dp, frame=fr)
    if obj.animation_data and obj.animation_data.action:
        for fc in iter_action_fcurves(obj.animation_data.action):
            if fc.data_path == dp:
                for kp in fc.keyframe_points:
                    kp.interpolation = 'CONSTANT'
                fc.update()


def write_cam_keys(cam_obj, f_start, locs, rots, lenses):
    clear_fcurves(cam_obj, ("location", "rotation_euler"))
    clear_fcurves(cam_obj.data, ("lens",))
    for i, (loc, rot, lens) in enumerate(zip(locs, rots, lenses)):
        fr = f_start + i
        cam_obj.location = loc
        cam_obj.rotation_euler = Euler((rot.x, rot.y, rot.z), 'XYZ')
        cam_obj.data.lens = lens
        cam_obj.keyframe_insert("location", frame=fr)
        cam_obj.keyframe_insert("rotation_euler", frame=fr)
        cam_obj.data.keyframe_insert("lens", frame=fr)

    for db, paths in ((cam_obj, ("location", "rotation_euler")), (cam_obj.data, ("lens",))):
        if db.animation_data and db.animation_data.action:
            for fc in iter_action_fcurves(db.animation_data.action):
                if fc.data_path in paths:
                    for kp in fc.keyframe_points:
                        kp.interpolation = 'BEZIER'
                        kp.handle_left_type = 'AUTO_CLAMPED'
                        kp.handle_right_type = 'AUTO_CLAMPED'
                    fc.update()


def look_dir_to_euler(az, el, roll_rad, prev_euler=None):
    """Gimbal-free camera Euler from world azimuth/elevation + pure local-Z roll."""
    c_el = math.cos(el)
    fwd = Vector((c_el * math.cos(az), c_el * math.sin(az), math.sin(el)))
    q_look = fwd.to_track_quat('-Z', 'Y')
    q_final = q_look @ Quaternion((0.0, 0.0, 1.0), roll_rad)
    e = q_final.to_euler('XYZ', prev_euler) if prev_euler is not None else q_final.to_euler('XYZ')
    return e


def make_lens_blood_drop_mat(name, max_alpha=0.86):
    """Photorealistic soft-bokeh crimson blood droplet on camera glass (100% immune to headlamp blowout)."""
    old = bpy.data.materials.get(name)
    if old:
        bpy.data.materials.remove(old)
    mat = bpy.data.materials.new(name)
    if hasattr(mat, "surface_render_method"):
        mat.surface_render_method = "BLENDED"
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")

    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])

    sx = nt.nodes.new("ShaderNodeMath"); sx.operation = "MULTIPLY_ADD"; sx.inputs[1].default_value = 2.0; sx.inputs[2].default_value = -1.0
    sy = nt.nodes.new("ShaderNodeMath"); sy.operation = "MULTIPLY_ADD"; sy.inputs[1].default_value = 2.0; sy.inputs[2].default_value = -1.0
    nt.links.new(sep.outputs["X"], sx.inputs[0])
    nt.links.new(sep.outputs["Y"], sy.inputs[0])

    comb = nt.nodes.new("ShaderNodeCombineXYZ")
    nt.links.new(sx.outputs["Value"], comb.inputs["X"])
    nt.links.new(sy.outputs["Value"], comb.inputs["Y"])
    vlen = nt.nodes.new("ShaderNodeVectorMath"); vlen.operation = "LENGTH"
    nt.links.new(comb.outputs["Vector"], vlen.inputs[0])

    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 3.2
    noise.inputs["Detail"].default_value = 4.0
    noise.inputs["Roughness"].default_value = 0.55
    nt.links.new(tc.outputs["Generated"], noise.inputs["Vector"])

    n_off = nt.nodes.new("ShaderNodeMath"); n_off.operation = "MULTIPLY_ADD"; n_off.inputs[1].default_value = 0.34; n_off.inputs[2].default_value = -0.17
    nt.links.new(noise.outputs["Fac"], n_off.inputs[0])

    r_pert = nt.nodes.new("ShaderNodeMath"); r_pert.operation = "ADD"
    nt.links.new(vlen.outputs["Value"], r_pert.inputs[0])
    nt.links.new(n_off.outputs["Value"], r_pert.inputs[1])

    alpha_ramp = nt.nodes.new("ShaderNodeValToRGB")
    alpha_ramp.color_ramp.interpolation = "EASE"
    alpha_ramp.color_ramp.elements[0].position = 0.56
    alpha_ramp.color_ramp.elements[0].color = (max_alpha, max_alpha, max_alpha, 1.0)
    alpha_ramp.color_ramp.elements[1].position = 0.86
    alpha_ramp.color_ramp.elements[1].color = (0.0, 0.0, 0.0, 1.0)
    nt.links.new(r_pert.outputs["Value"], alpha_ramp.inputs["Fac"])

    col_ramp = nt.nodes.new("ShaderNodeValToRGB")
    col_ramp.color_ramp.interpolation = "EASE"
    col_ramp.color_ramp.elements[0].position = 0.10
    col_ramp.color_ramp.elements[0].color = (0.48, 0.018, 0.010, 1.0)
    e_mid = col_ramp.color_ramp.elements.new(0.54)
    e_mid.color = (0.18, 0.004, 0.003, 1.0)
    col_ramp.color_ramp.elements[2].position = 0.82
    col_ramp.color_ramp.elements[2].color = (0.06, 0.001, 0.001, 1.0)
    nt.links.new(r_pert.outputs["Value"], col_ramp.inputs["Fac"])

    comb_h = nt.nodes.new("ShaderNodeCombineXYZ")
    hx = nt.nodes.new("ShaderNodeMath"); hx.operation = "ADD"; hx.inputs[1].default_value = 0.24
    hy = nt.nodes.new("ShaderNodeMath"); hy.operation = "ADD"; hy.inputs[1].default_value = -0.26
    nt.links.new(sx.outputs["Value"], hx.inputs[0])
    nt.links.new(sy.outputs["Value"], hy.inputs[0])
    nt.links.new(hx.outputs["Value"], comb_h.inputs["X"])
    nt.links.new(hy.outputs["Value"], comb_h.inputs["Y"])
    hlen = nt.nodes.new("ShaderNodeVectorMath"); hlen.operation = "LENGTH"
    nt.links.new(comb_h.outputs["Vector"], hlen.inputs[0])

    h_ramp = nt.nodes.new("ShaderNodeValToRGB")
    h_ramp.color_ramp.interpolation = "EASE"
    h_ramp.color_ramp.elements[0].position = 0.0
    h_ramp.color_ramp.elements[0].color = (0.52, 0.52, 0.52, 1.0)
    h_ramp.color_ramp.elements[1].position = 0.24
    h_ramp.color_ramp.elements[1].color = (0.0, 0.0, 0.0, 1.0)
    nt.links.new(hlen.outputs["Value"], h_ramp.inputs["Fac"])

    mix_col = nt.nodes.new("ShaderNodeMix")
    mix_col.data_type = "RGBA"
    mix_col.inputs[7].default_value = (1.0, 0.42, 0.34, 1.0)
    nt.links.new(h_ramp.outputs["Color"], mix_col.inputs[0])
    nt.links.new(col_ramp.outputs["Color"], mix_col.inputs[6])

    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Strength"].default_value = 1.05
    nt.links.new(mix_col.outputs[2], em.inputs["Color"])

    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    mix_sh = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(alpha_ramp.outputs["Color"], mix_sh.inputs["Fac"])
    nt.links.new(tr.outputs["BSDF"], mix_sh.inputs[1])
    nt.links.new(em.outputs["Emission"], mix_sh.inputs[2])
    nt.links.new(mix_sh.outputs["Shader"], out.inputs["Surface"])
    return mat


def install_right_glance_blood_drop(follow_obj, f_splat=106, f_card_on=149, f_card_off=182, f_end=186):
    """Idempotently attach ONE crisp soft-bokeh crimson blood drop to `Active_ShotCamera_Follow` at F106 (looking RIGHT)."""
    for o in list(bpy.data.objects):
        if o.name.startswith("S01_LensBlood"):
            bpy.data.objects.remove(o, do_unlink=True)

    col = bpy.data.collections.get("05_Shot01_Camera_And_Blocking") or bpy.context.scene.collection
    mat_blood = make_lens_blood_drop_mat("S01_LensBloodDrop_Mat", max_alpha=0.86)
    mat_micro = make_lens_blood_drop_mat("S01_LensBloodMicro_Mat", max_alpha=0.80)
    mat_trail = make_lens_blood_drop_mat("S01_LensBloodTrail_Mat", max_alpha=0.45)

    root = bpy.data.objects.new("S01_LensBloodDrops_Root", None)
    col.objects.link(root)
    root.parent = follow_obj
    root.location = (0.0, 0.0, -0.18)
    root.rotation_euler = (0.0, 0.0, 0.0)

    def _card(name, w, h, rot_z_deg, mat):
        bpy.ops.mesh.primitive_plane_add(size=1.0, location=(0, 0, 0))
        o = bpy.context.active_object
        o.name = name
        o.scale = (w, h, 1.0)
        bpy.ops.object.transform_apply(scale=True)
        for c in list(o.users_collection):
            c.objects.unlink(o)
        col.objects.link(o)
        o.parent = root
        o.rotation_euler = (0.0, 0.0, math.radians(rot_z_deg))
        o.data.materials.append(mat)
        if hasattr(o, "visible_shadow"):
            o.visible_shadow = False
        return o

    # Single vivid main blood drop hitting upper-right-center of lens at F106 while glancing RIGHT!
    d1_x, d1_y0 = 0.036, 0.024
    d1 = _card("S01_LensBloodDrop_01_Main", 0.025, 0.029, 8.0, mat_blood)
    t1 = _card("S01_LensBloodTrail_01", 0.009, 0.018, 0.0, mat_trail)
    objs = [d1, t1]

    for fr in range(f_splat - 1, f_end + 1):
        if fr < f_splat:
            d1.location = (d1_x, d1_y0, 0.0); d1.scale = (0.001, 0.001, 1.0)
            t1.location = (d1_x, d1_y0, 0.0004); t1.scale = (0.001, 0.001, 1.0)
        elif fr <= f_splat + 3:
            u_s = (fr - f_splat + 1) / 4.0
            sc = lerp(0.32, 1.06, smoothstep(0.0, 1.0, u_s))
            d1.location = (d1_x, d1_y0, 0.0); d1.scale = (sc, sc, 1.0)
            t1.location = (d1_x, d1_y0, 0.0004); t1.scale = (0.45, 0.25, 1.0)
        else:
            u_g = min(1.0, (fr - (f_splat + 3)) / 75.0)
            slide = 0.036 * (u_g ** 1.2)
            d1.location = (d1_x + 0.0018 * math.sin(u_g * 5.0), d1_y0 - slide, 0.0)
            d1.scale = (lerp(1.02, 0.86, u_g), lerp(1.02, 1.24, u_g), 1.0)
            t1.location = (d1_x, d1_y0 - slide * 0.48, 0.0004)
            t1.scale = (0.85, max(0.35, (slide + 0.006) / 0.014), 1.0)
        d1.keyframe_insert("location", frame=fr); d1.keyframe_insert("scale", frame=fr)
        t1.keyframe_insert("location", frame=fr); t1.keyframe_insert("scale", frame=fr)

    # 4 fine satellite micro-splatter droplets spraying outward from impact!
    for idx, (dx, dy, w, h, rz) in enumerate([
        ( 0.014,  0.011, 0.0078, 0.0085, 22.0),
        (-0.014,  0.008, 0.0068, 0.0074, -35.0),
        ( 0.010, -0.012, 0.0064, 0.0070, 48.0),
        ( 0.019, -0.004, 0.0050, 0.0054, -12.0),
    ]):
        md = _card(f"S01_LensBloodMicro_01_{idx}", w, h, rz, mat_micro)
        objs.append(md)
        for fr in (f_splat - 1, f_splat, f_splat + 2, f_end):
            if fr < f_splat:
                md.location = (d1_x, d1_y0, -0.0002); md.scale = (0.001, 0.001, 1.0)
            elif fr == f_splat:
                md.location = (d1_x + dx * 0.45, d1_y0 + dy * 0.45, -0.0002); md.scale = (0.70, 0.70, 1.0)
            else:
                md.location = (d1_x + dx, d1_y0 + dy, -0.0002); md.scale = (1.0, 1.0, 1.0)
            md.keyframe_insert("location", frame=fr); md.keyframe_insert("scale", frame=fr)

    for o in objs:
        set_const_fcurve_keys(o, "hide_viewport", [(1, True), (f_splat, False), (f_card_on, True), (f_card_off, False)])
        set_const_fcurve_keys(o, "hide_render",   [(1, True), (f_splat, False), (f_card_on, True), (f_card_off, False)])
    return root


def main():
    do_qa = "--qa" in sys.argv
    bpy.ops.wm.open_mainfile(filepath=SHOT01_BLEND)
    sc = bpy.context.scene
    # Trim ONLY the opening straight-tunnel run: start cleanly from the T-junction corner (F42..186 = 4.83s)!
    CORNER_START_FRAME = 42
    sc.frame_start = CORNER_START_FRAME
    sc.frame_end = 186

    c_a = bpy.data.objects["CAM_S01a_Sprint_Turn"]
    c_b = bpy.data.objects["CAM_S01b_CrimeScene_3rdHeart"]
    c_c = bpy.data.objects["CAM_S01c_LookUp_20Eyes"]
    c_d = bpy.data.objects["CAM_S01d_BossCard_Freeze"]
    c_e = bpy.data.objects["CAM_S01e_Lunge_Handoff"]

    dt = 1.0 / 30.0
    LOOKUP_CUT_FRAME = 114  # S01b (76..113: brake onto headlamp -> LEFT -> RIGHT) -> S01c (114..148: whip UP!)

    # =========================================================================
    # 1) CANONICAL CONTINUOUS POV TRAJECTORY (F1..148)
    #    Built directly from canonical waypoints so re-runs are 100% idempotent!
    # =========================================================================
    pov_path = [
        (1,   ( 0.36, -11.00, 1.54)),
        (22,  ( 0.34,  -6.30, 1.54)),
        (42,  ( 0.32,  -1.60, 1.54)),
        (52,  ( 0.45,   1.45, 1.54)),
        (64,  ( 2.05,   2.70, 1.53)),
        (76,  ( 3.92,   2.55, 1.50)),
        (82,  ( 4.20,   2.48, 1.48)),
        (115, ( 4.20,   2.48, 1.48)),  # Hold position during headlamp lock + LEFT/RIGHT search glance
        (125, ( 4.02,   2.48, 1.46)),  # Terrified recoil on sudden upward whip-tilt
        (148, ( 3.95,   2.48, 1.46)),
    ]
    aim_path_run = [
        (1,   ( 0.14,  -4.80, 1.32)),
        (22,  ( 0.14,   0.40, 1.32)),
        (42,  ( 0.42,   3.55, 1.32)),
        (54,  ( 3.45,   3.55, 1.24)),
        (66,  ( 6.95,   3.65, 1.05)),
        (80,  ( 8.20,   3.65, 0.58)),  # Locked straight onto Lao Zhao's lit yellow hard hat!
        (115, ( 8.20,   3.65, 0.58)),
    ]

    spine_loc = []
    spine_az = []
    spine_el = []
    prev_az = None

    for fr in range(1, 149):
        p = eval_catmull_path(pov_path, fr)

        # Base aim: follow corridor -> headlamp (F1..115), then snappy whip-tilt up to 20 eyes + Brain (F115..124)!
        if fr <= 115:
            a = eval_catmull_path(aim_path_run, fr)
        elif fr <= 124:
            u_whip = (fr - 115) / 9.0
            ease_out = 1.0 - (1.0 - u_whip) ** 3.0
            a = Vector((
                lerp(8.20, 8.75, ease_out),
                lerp(3.65, 3.65, ease_out),
                lerp(0.58, 5.20, ease_out),
            ))
        else:
            a = Vector((8.75, 3.65, 5.20))

        # Slight glances toward shattered hearts 1 & 2 during sprint
        if fr <= 45:
            a.x += -0.25 * math.exp(-((fr - 13.0) / 6.5) ** 2) + 0.35 * math.exp(-((fr - 32.0) / 6.5) ** 2)

        d = a - p
        az = math.atan2(d.y, d.x)
        if prev_az is not None:
            while az - prev_az > math.pi:
                az -= math.tau
            while az - prev_az < -math.pi:
                az += math.tau
        prev_az = az
        el = math.atan2(d.z, math.hypot(d.x, d.y))

        # ---------------------------------------------------------------------
        # LEFT -> RIGHT FRANTIC HEADLAMP SEARCH GLANCE (F84..115) BEFORE LOOK-UP!
        #   - F76..84: Clearly register Lao Zhao's empty glowing yellow hard hat on the ground
        #   - F85..98: Glance LEFT (+38 deg yaw, +12 deg pitch) checking left cavern & Lao Chen
        #   - F99..112: Whip-glance RIGHT (-38 deg yaw, +14 deg pitch) checking dark right wing
        #   - F113..116: Snap back center + tense 2-frame anticipation dip before whipping UP!
        # ---------------------------------------------------------------------
        left_w = smoothstep(84.0, 89.0, fr) * (1.0 - smoothstep(96.0, 100.0, fr))
        right_w = smoothstep(98.5, 103.5, fr) * (1.0 - smoothstep(110.5, 114.5, fr))

        az += math.radians(38.0) * left_w - math.radians(38.0) * right_w
        el += math.radians(12.5) * left_w + math.radians(14.0) * right_w

        # Natural subtle body lean shifting weight left/right while scanning with headlamp
        p.y += 0.055 * left_w - 0.055 * right_w
        p.z += 0.014 * (left_w + right_w)

        # Crisp 2-frame downward tense anticipation dip right before F116 upward whip-tilt
        if 113 <= fr <= 117:
            ant = math.sin(((fr - 113.0) / 4.0) * math.pi)
            el -= math.radians(2.4) * ant
            p.z -= 0.022 * ant

        spine_loc.append(p)
        spine_az.append(az)
        spine_el.append(el)

    # =========================================================================
    # 2) SECOND-ORDER SPRING-DAMPER PHYSICS (Real Camera Mass + Neck Gimbal Inertia)
    #    - Location: heavy torso inertia (freq=2.20 Hz, zeta=0.78 -> forward brake momentum + plush settle)
    #    - Azimuth / Elevation: responsive human neck inertia (freq=2.85 Hz, zeta=0.66 -> crisp L/R scan
    #      & explosive upward whip-tilt with organic overshoot & silky settle!)
    # =========================================================================
    init_vel_loc = (spine_loc[2] - spine_loc[0]) / (2.0 * dt)
    damped_loc = spring_damper_vec3(spine_loc, dt=dt, freq_hz=2.20, zeta=0.78, init_vec=spine_loc[0], init_vel=init_vel_loc)
    damped_az = spring_damper_1d(spine_az, dt=dt, freq_hz=2.85, zeta=0.66, init_val=spine_az[0])
    damped_el = spring_damper_1d(spine_el, dt=dt, freq_hz=2.85, zeta=0.66, init_val=spine_el[0])

    # =========================================================================
    # 3) HUMAN HANDHELD BIOMECHANICS (Footsteps, Banking, Skid Dip, Micro-Breath, Shock Cant)
    # =========================================================================
    n_abc = len(damped_loc)
    final_loc_abc = []
    final_rot_abc = []
    final_lens_abc = []
    prev_e = None

    for i in range(n_abc):
        fr = 1 + i
        t = fr * dt
        p = damped_loc[i].copy()
        az = damped_az[i]
        el = damped_el[i]

        # Sprint stride energy envelope (full during F1..66, decays smoothly into F66..83 skid stop)
        run_w = 1.0 - smoothstep(66.0, 83.0, fr)
        stride_ph = t * 2.85 * math.tau
        step_dip = -0.042 * (max(0.0, math.sin(stride_ph)) ** 1.65) + 0.022 * math.cos(stride_ph)
        step_sway_lat = 0.032 * math.sin(stride_ph * 0.5)

        # Angular yaw velocity drives BOTH right-turn banking (sprint) AND organic head-cant during L/R scan!
        az_vel = (damped_az[min(n_abc - 1, i + 1)] - damped_az[max(0, i - 1)]) / (2.0 * dt)
        turn_bank = max(-math.radians(6.0), min(math.radians(6.0), -az_vel * 0.11)) * smoothstep(38.0, 48.0, fr) * (1.0 - smoothstep(74.0, 84.0, fr))
        glance_cant = max(-math.radians(2.8), min(math.radians(2.8), az_vel * 0.022)) * smoothstep(82.0, 86.0, fr) * (1.0 - smoothstep(113.0, 117.0, fr))

        # Skid brake knee-absorption dip (F75..88)
        brake_env = math.exp(-((fr - 80.0) / 4.8) ** 2)
        brake_z = -0.044 * brake_env
        brake_el = -math.radians(2.4) * brake_env

        # Alive handheld micro-breath & nervous tremor when stopped (F82..148)
        stop_w = smoothstep(80.0, 90.0, fr)
        breath_z = 0.010 * math.sin(t * 2.1) + 0.0035 * math.sin(t * 5.3 + 1.1)
        breath_el = math.radians(0.55 * math.sin(t * 2.1 - 0.5) + 0.22 * math.cos(t * 4.7))
        breath_az = math.radians(0.45 * math.sin(t * 1.45 + 0.8) + 0.18 * math.sin(t * 3.9))
        breath_roll = math.radians(0.42 * math.sin(t * 1.7 + 2.1))

        # Shock recoil & startled cant on upward whip-tilt (F117..148)
        shock_env = smoothstep(117.0, 127.0, fr)
        shock_jolt = math.exp(-((fr - 124.0) / 4.2) ** 2)
        p.x -= 0.06 * shock_env
        shock_roll = math.radians(2.2) * shock_jolt

        # Lateral footstep sway perpendicular to travel direction
        if fr < 52:
            p.x += step_sway_lat * run_w
        else:
            p.y += step_sway_lat * run_w
        p.z += step_dip * run_w + brake_z + breath_z * stop_w

        el += math.radians(1.5 * math.sin(stride_ph - 0.7)) * run_w + brake_el + breath_el * stop_w
        az += math.radians(1.0 * math.sin(stride_ph * 0.5)) * run_w + breath_az * stop_w
        # Subtle human startled micro-flinch when blood drop splats onto lens while looking RIGHT (F106)!
        blood_flinch_roll = math.radians(1.7) * math.exp(-((fr - 107.5) / 2.2) ** 2)
        roll_rad = (
            turn_bank
            + glance_cant
            + shock_roll
            + blood_flinch_roll
            + math.radians(1.7 * math.sin(stride_ph * 0.5 + 0.3)) * run_w
            + breath_roll * stop_w
        )

        e = look_dir_to_euler(az, el, roll_rad, prev_e)
        prev_e = e.copy()

        # Subtle tense focal creep once locked onto the 20 staring eyes (26.0 -> 27.6mm)
        lens = 26.0 + 1.6 * smoothstep(122.0, 146.0, fr)

        final_loc_abc.append(p)
        final_rot_abc.append(Vector((e.x, e.y, e.z)))
        final_lens_abc.append(lens)

    # Split cleanly into S01a (1..75), S01b (76..113), S01c (114..148)
    cut_idx = LOOKUP_CUT_FRAME - 1  # 113
    write_cam_keys(c_a, 1,                final_loc_abc[0:75],       final_rot_abc[0:75],       final_lens_abc[0:75])
    write_cam_keys(c_b, 76,               final_loc_abc[75:cut_idx], final_rot_abc[75:cut_idx], final_lens_abc[75:cut_idx])
    write_cam_keys(c_c, LOOKUP_CUT_FRAME, final_loc_abc[cut_idx:],   final_rot_abc[cut_idx:],   final_lens_abc[cut_idx:])

    # =========================================================================
    # 4) S01d Boss Card Freeze (F149..181): Canonical Exponential Ease-Out Speed-Ramp
    # =========================================================================
    d_locs, d_rots, d_lens = [], [], []
    prev_ed = None
    for i in range(33):  # F149..181
        u = i / 32.0
        eased = (1.0 - math.exp(-u * 3.4)) / (1.0 - math.exp(-3.4))
        p = Vector((lerp(3.50, 4.18, eased), lerp(2.55, 2.38, eased), lerp(1.55, 1.98, eased)))
        a = Vector((8.75, lerp(5.75, 5.45, eased), lerp(5.12, 4.88, eased)))
        d = a - p
        az = math.atan2(d.y, d.x)
        el = math.atan2(d.z, math.hypot(d.x, d.y))
        roll_rad = math.radians(1.4) * eased
        e = look_dir_to_euler(az, el, roll_rad, prev_ed)
        prev_ed = e.copy()
        d_locs.append(p)
        d_rots.append(Vector((e.x, e.y, e.z)))
        d_lens.append(26.0 + 0.6 * eased)
    write_cam_keys(c_d, 149, d_locs, d_rots, d_lens)

    # =========================================================================
    # 5) S01e Post-Card Lunge Handoff (F182..186): Canonical Spring-Damped Recoil
    # =========================================================================
    e_raw_p, e_raw_az, e_raw_el = [], [], []
    for i in range(5):  # F182..186
        u = i / 4.0
        p = Vector((lerp(3.75, 3.45, u), lerp(2.45, 2.35, u), lerp(1.46, 1.42, u)))
        a = Vector((lerp(7.40, 6.45, u), lerp(3.30, 3.00, u), lerp(4.25, 3.35, u)))
        d = a - p
        e_raw_p.append(p)
        e_raw_az.append(math.atan2(d.y, d.x))
        e_raw_el.append(math.atan2(d.z, math.hypot(d.x, d.y)))
    e_locs = spring_damper_vec3(e_raw_p, dt=dt, freq_hz=4.5, zeta=0.65, init_vec=e_raw_p[0])
    e_azs = spring_damper_1d(e_raw_az, dt=dt, freq_hz=4.5, zeta=0.65, init_val=e_raw_az[0])
    e_els = spring_damper_1d(e_raw_el, dt=dt, freq_hz=4.5, zeta=0.65, init_val=e_raw_el[0])
    e_rots = []
    prev_ee = None
    for i, (az, el) in enumerate(zip(e_azs, e_els)):
        u = i / 4.0
        e = look_dir_to_euler(az, el, math.radians(-3.2 * u), prev_ee)
        prev_ee = e.copy()
        e_rots.append(Vector((e.x, e.y, e.z)))
    write_cam_keys(c_e, 182, e_locs, e_rots, [26.0] * 5)

    # =========================================================================
    # 6) SYNC MARKERS, VISIBILITY CUTS, FOLLOW CONSTRAINTS, LIGHT & SCANNER TO F114
    # =========================================================================
    for m in sc.timeline_markers:
        if m.camera == c_a:
            m.frame = CORNER_START_FRAME
        elif m.camera == c_b:
            m.name = "S01b 见头灯+左右环顾"
        elif m.camera == c_c:
            m.frame = LOOKUP_CUT_FRAME
            m.name = "S01c 抬头20眼+大脑"

    set_const_fcurve_keys(c_b, "hide_viewport", [(1, True), (76, False), (LOOKUP_CUT_FRAME, True)])
    set_const_fcurve_keys(c_c, "hide_viewport", [(1, True), (LOOKUP_CUT_FRAME, False), (149, True)])

    follow = bpy.data.objects.get("Active_ShotCamera_Follow")
    if follow is not None:
        set_constraint_const_keys(follow, "Track_CAM_S01b_CrimeScene_3rdHeart", [(1, 0.0), (76, 1.0), (LOOKUP_CUT_FRAME, 0.0)])
        set_constraint_const_keys(follow, "Track_CAM_S01c_LookUp_20Eyes",       [(1, 0.0), (LOOKUP_CUT_FRAME, 1.0), (149, 0.0)])
        # Remove any lens blood drop objects for Douyin/Bilibili compliance (clean corner sprint -> look-up reveal!)
        for o in list(bpy.data.objects):
            if o.name.startswith("S01_LensBlood"):
                bpy.data.objects.remove(o, do_unlink=True)

    # Sync overhead Vault Boss Rim Light ramp with the F114 look-up reveal
    rim_obj = bpy.data.objects.get("S01_Vault_BossRimLight")
    if rim_obj and rim_obj.data:
        clear_fcurves(rim_obj.data, ("energy",))
        for fr, en in [(1, 0.0), (110, 35.0), (124, 310.0), (148, 330.0), (186, 340.0)]:
            rim_obj.data.energy = en
            rim_obj.data.keyframe_insert(data_path="energy", frame=fr)

    # Sync left Bio-Scanner subtle drop with F114 look-up
    scanner_root = bpy.data.objects.get("CONTAIN03_LeftScanner_Root")
    if scanner_root is not None:
        clear_fcurves(scanner_root, ("location", "rotation_euler"))
        for fr in range(1, 187):
            t_sec = (fr - 1) / 30.0
            if fr <= 78:
                sprint_w = 1.0 - smoothstep(62.0, 78.0, fr)
                ph_s = t_sec * math.pi * 2.95 - 0.55
                sx = -0.238 + 0.014 * math.sin(ph_s * 0.5) * sprint_w
                sy = lerp(-0.182, -0.198, 1.0 - sprint_w) + (0.026 * abs(math.sin(ph_s)) - 0.012) * sprint_w
                sz = -0.455 + 0.014 * math.cos(ph_s) * sprint_w
                srx = -22.0 + (6.0 * math.sin(ph_s) - 2.0) * sprint_w
                sry = 24.0 + 3.0 * math.sin(ph_s * 0.5) * sprint_w
                srz = -14.0 + 5.0 * math.cos(ph_s * 0.5) * sprint_w
                scanner_root.location = (sx, sy, sz)
                scanner_root.rotation_euler = (math.radians(srx), math.radians(sry), math.radians(srz))
            elif fr <= 181:
                u_drop = smoothstep(114.0, 122.0, fr)
                scanner_root.location = (-0.242, lerp(-0.198, -0.252, u_drop), -0.455)
                scanner_root.rotation_euler = (math.radians(lerp(-20.0, -10.0, u_drop)), math.radians(24.0), math.radians(-14.0))
            else:
                scanner_root.location = (-0.242, -0.220, -0.455)
                scanner_root.rotation_euler = (math.radians(-16.0), math.radians(24.0), math.radians(-14.0))
            scanner_root.keyframe_insert("location", frame=fr)
            scanner_root.keyframe_insert("rotation_euler", frame=fr)

    # Re-lock ALL 40 Creeper eye-tracking constraints cleanly onto `Active_ShotCamera_Follow`
    fixed_tracks = 0
    if follow is not None:
        for obj in bpy.data.objects:
            for con in obj.constraints:
                if con.type in ("TRACK_TO", "DAMPED_TRACK") and con.target is None:
                    con.target = follow
                    fixed_tracks += 1
            if obj.type == 'ARMATURE' and obj.pose:
                for pb in obj.pose.bones:
                    for con in pb.constraints:
                        if con.type in ("TRACK_TO", "DAMPED_TRACK") and con.target is None:
                            con.target = follow
                            fixed_tracks += 1

    sc.frame_set(CORNER_START_FRAME)
    bpy.ops.wm.save_as_mainfile(filepath=SHOT01_BLEND, compress=True)
    print(f"[POLISHED SHOT 01 CORNER(F42) + L->R(BLOOD F106)->UP + DAMPING] {SHOT01_BLEND} (re-locked {fixed_tracks} tracks)")

    diag = [
        (1,   "Start"),
        (52,  "TurnBank"),
        (82,  "HeadlampLock"),
        (93,  "GlanceLEFT"),
        (107, "GlanceRIGHT"),
        (115, "WhipAnticip"),
        (125, "WhipOvershoot"),
        (136, "EyeLockSettle"),
        (152, "CardPunch"),
        (176, "CardDampSlow"),
    ]
    for fr, label in diag:
        sc.frame_set(fr)
        cam = sc.camera
        p = cam.location
        r = [round(math.degrees(a), 1) for a in cam.rotation_euler]
        print(f"  f={fr:3d} [{label:13s}] cam={cam.name:28s} loc=({p.x:+.2f},{p.y:+.2f},{p.z:+.2f}) rot={r} lens={cam.data.lens:.1f}")

    if do_qa:
        os.makedirs(PREVIEW_DIR, exist_ok=True)
        sc.render.engine = 'BLENDER_EEVEE'
        sc.render.resolution_x = 960
        sc.render.resolution_y = 540
        sc.render.resolution_percentage = 100
        if hasattr(sc.eevee, "taa_render_samples"):
            sc.eevee.taa_render_samples = 24
        qa_frames = [
            (82,  "s01_lr_qa_01_f082_headlamp.png"),
            (93,  "s01_lr_qa_02_f093_left.png"),
            (107, "s01_lr_qa_03_f107_right.png"),
            (132, "s01_lr_qa_04_f132_up20eyes.png"),
        ]
        for fr, fn in qa_frames:
            sc.frame_set(fr)
            out_p = os.path.join(PREVIEW_DIR, fn)
            sc.render.filepath = out_p
            bpy.ops.render.render(write_still=True)
            print(f"  [QA RENDERED] {out_p}")


if __name__ == "__main__":
    main()
