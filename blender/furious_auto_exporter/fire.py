"""Firing effects for the fire animations: a muzzle flash with its light at tag_flash and a brass
casing thrown from tag_brass, on every shot. The recoil itself is in the game's animation.

A shot is found where the bolt (j_bolt) starts to move back; without a bolt, on the second frame."""

import math
import bpy
from mathutils import Matrix, Vector

FLASH_FRAMES = 2            # frames the flash stays (at 60 fps, about 1/30 s)
CASING_FRAMES = 24          # how long a casing flies before it leaves the shot
GRAVITY = 9.8


def shot_frames(scene, weapon):
    """Frames where a shot goes off."""
    bolt = weapon.pose.bones.get("j_bolt")
    if bolt is None:
        return [scene.frame_start + 1]
    shots, was = [], False
    for f in range(scene.frame_start, scene.frame_end + 1):
        scene.frame_set(f)
        moving = bolt.location.length > 0.5          # cast units (cm)
        if moving and not was:
            shots.append(max(scene.frame_start, f - 1))
        was = moving
    scene.frame_set(scene.frame_start)
    return shots or [scene.frame_start + 1]


def _emission(name, color, strength, soft=True, size=(0.16, 0.05, 0.05)):
    """A glowing material that fades to clear away from the object's center (a soft blob)."""
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    mat.use_nodes = True
    if hasattr(mat, "blend_method"):
        mat.blend_method = "BLEND"
    if hasattr(mat, "surface_render_method"):
        mat.surface_render_method = "BLENDED"
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    emit = nt.nodes.new("ShaderNodeEmission")
    emit.inputs["Color"].default_value = color
    emit.inputs["Strength"].default_value = strength
    clear = nt.nodes.new("ShaderNodeBsdfTransparent")
    mix = nt.nodes.new("ShaderNodeMixShader")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    grad = nt.nodes.new("ShaderNodeTexGradient")
    grad.gradient_type = "QUADRATIC_SPHERE" if soft else "SPHERICAL"
    mp = nt.nodes.new("ShaderNodeMapping")          # the mesh's size -> 0..1, so the glow fades to its edge
    mp.inputs["Scale"].default_value = tuple(1.0 / s for s in size)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    nt.links.new(mp.outputs[0], grad.inputs["Vector"])
    nt.links.new(grad.outputs["Fac"], mix.inputs["Fac"])
    nt.links.new(clear.outputs[0], mix.inputs[1])
    nt.links.new(emit.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs[0])
    return mat


def _flash_mesh(name, length=0.16, radius=0.05):
    """Three crossed petals along +X and a round front: reads as a flash from any angle."""
    me = bpy.data.meshes.new(name)
    verts, faces = [], []
    for k in range(3):
        a = math.pi * k / 3
        side = Vector((0, math.cos(a), math.sin(a))) * radius
        i = len(verts)
        verts += [Vector((-0.01, 0, 0)) - side, Vector((-0.01, 0, 0)) + side,
                  Vector((length, 0, 0)) + side * 0.4, Vector((length, 0, 0)) - side * 0.4]
        faces.append((i, i + 1, i + 2, i + 3))
    i = len(verts)
    for k in range(10):                               # the round face, square to the barrel
        a = 2 * math.pi * k / 10
        verts.append(Vector((0.005, math.cos(a), math.sin(a))) * 1.0 * Vector((1, radius, radius)))
    faces.append(tuple(range(i, i + 10)))
    me.from_pydata([tuple(v) for v in verts], [], faces)
    return me


def _casing_mesh(name, length=0.045, radius=0.0048):
    me = bpy.data.meshes.new(name)
    n = 24
    verts = [(x, radius * math.cos(2 * math.pi * k / n), radius * math.sin(2 * math.pi * k / n))
             for x in (0.0, length) for k in range(n)]
    faces = [(k, (k + 1) % n, n + (k + 1) % n, n + k) for k in range(n)]
    faces += [tuple(range(n)), tuple(range(2 * n - 1, n - 1, -1))]
    me.from_pydata(verts, [], faces)
    for poly in me.polygons[:n]:                      # round sides, flat ends
        poly.use_smooth = True
    mat = bpy.data.materials.get("FAE Brass") or bpy.data.materials.new("FAE Brass")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf is not None:
        bsdf.inputs["Base Color"].default_value = (0.85, 0.6, 0.25, 1)
        bsdf.inputs["Metallic"].default_value = 1.0
        bsdf.inputs["Roughness"].default_value = 0.25
    me.materials.append(mat)
    return me


def _visible(obj, frames_on, scene):
    """Keys the object visible only on the given frames (render and viewport)."""
    obj.hide_render = obj.hide_viewport = True
    obj.keyframe_insert("hide_render", frame=scene.frame_start)
    obj.keyframe_insert("hide_viewport", frame=scene.frame_start)
    for f0, f1 in frames_on:
        for f, hide in ((f0, False), (f1, True)):
            obj.hide_render = obj.hide_viewport = hide
            obj.keyframe_insert("hide_render", frame=f)
            obj.keyframe_insert("hide_viewport", frame=f)
    for fc in _curves(obj):
        for k in fc.keyframe_points:
            k.interpolation = "CONSTANT"


def _curves(obj):
    ad = obj.animation_data
    act = ad.action if ad else None
    if act is None:
        return []
    if hasattr(act, "fcurves"):
        return list(act.fcurves)
    out = []
    for layer in getattr(act, "layers", []):
        for strip in layer.strips:
            for bag in strip.channelbags:
                out += list(bag.fcurves)
    return out


def add_effects(context, weapon, flash=True, casings=True):
    """Adds the flash and the casings to the weapon for every shot of the scene's animation.
    Returns the shot frames."""
    scene = context.scene
    shots = shot_frames(scene, weapon)
    col = bpy.data.collections.get("FAE Fire") or bpy.data.collections.new("FAE Fire")
    if col.name not in scene.collection.children:
        scene.collection.children.link(col)
    if flash and "tag_flash" in weapon.pose.bones:
        fl = bpy.data.objects.new("FAE Muzzle Flash", _flash_mesh("FAE Muzzle Flash"))
        fl.data.materials.append(_emission("FAE Flash", (1.0, 0.42, 0.08, 1), 12.0))
        col.objects.link(fl)
        light = bpy.data.objects.new("FAE Flash Light", bpy.data.lights.new("FAE Flash Light", "POINT"))
        light.data.color, light.data.shadow_soft_size = (1.0, 0.6, 0.25), 0.05
        col.objects.link(light)
        for obj, kinds in ((fl, ("COPY_LOCATION", "COPY_ROTATION")), (light, ("COPY_LOCATION",))):
            for kind in kinds:                    # follows the muzzle, keeps its own size in meters
                con = obj.constraints.new(kind)
                con.target, con.subtarget = weapon, "tag_flash"
        light.data.energy = 0.0
        light.data.keyframe_insert("energy", frame=scene.frame_start)
        for f in shots:
            for ff, e in ((f, 0.0), (f + 1, 60.0), (f + FLASH_FRAMES + 1, 0.0)):
                light.data.energy = e
                light.data.keyframe_insert("energy", frame=ff)
        _visible(fl, [(f + 1, f + FLASH_FRAMES + 1) for f in shots], scene)
        for i, f in enumerate(shots):                 # a different twist each shot
            fl.rotation_mode = "XYZ"
            fl.rotation_euler.x = i * 1.1
            fl.keyframe_insert("rotation_euler", index=0, frame=f + 1)
    if casings and "tag_brass" in weapon.pose.bones:
        me = _casing_mesh("FAE Casing")
        fps = scene.render.fps / max(1e-6, scene.render.fps_base)
        for i, f in enumerate(shots):
            scene.frame_set(f + 1)
            m = weapon.matrix_world @ weapon.pose.bones["tag_brass"].matrix
            q = weapon.matrix_world.to_quaternion() @ weapon.pose.bones["j_gun"].matrix.to_quaternion() \
                if "j_gun" in weapon.pose.bones else weapon.matrix_world.to_quaternion()
            right, up, back = q @ Vector((0, -1, 0)), Vector((0, 0, 1)), q @ Vector((-1, 0, 0))
            v0 = right * 2.4 + up * 1.4 + back * 0.4
            c = bpy.data.objects.new(f"FAE Casing {i + 1}", me)
            col.objects.link(c)
            start = m.to_translation()
            c.rotation_mode = "XYZ"
            for k in range(CASING_FRAMES + 1):
                t = k / fps
                c.location = start + v0 * t + Vector((0, 0, -0.5 * GRAVITY * t * t))
                c.rotation_euler = (q @ Vector((0, 0, 1))).to_track_quat("X", "Z").to_euler()
                c.rotation_euler.z += 14.0 * t
                c.rotation_euler.y += 9.0 * t
                c.keyframe_insert("location", frame=f + 1 + k)
                c.keyframe_insert("rotation_euler", frame=f + 1 + k)
            _visible(c, [(f + 1, f + 2 + CASING_FRAMES)], scene)
        scene.frame_set(scene.frame_start)
    return shots
