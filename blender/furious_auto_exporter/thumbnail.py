"""Renders small pictures for the launcher cards: a side view of a weapon, a front view of a character.

Run from the launcher as: blender -b --python-expr "...thumbnail.render_file(cast, png)".
"""
import math
import bpy
from mathutils import Vector
from . import importer


def _bounds(objs):
    lo = Vector((1e9, 1e9, 1e9))
    hi = Vector((-1e9, -1e9, -1e9))
    for o in objs:
        for c in o.bound_box:
            w = o.matrix_world @ Vector(c)
            lo = Vector(map(min, lo, w))
            hi = Vector(map(max, hi, w))
    return lo, hi


def render_file(cast_path, out_png, width=768, height=320, samples=24, kind="weapon"):
    """Imports cast_path (one file or a list: body, head...) into an empty scene and writes a
    transparent picture to out_png: a side view for a weapon, a front view for a character."""
    scene = bpy.context.scene
    for o in list(scene.objects):      # start from an empty scene (keeps the user's add-ons)
        bpy.data.objects.remove(o)
    for c in (cast_path if isinstance(cast_path, (list, tuple)) else [cast_path]):
        importer.import_cast(bpy.context, c)
    if kind == "character":                 # the bind pose holds the arms up: let them hang
        from . import stances
        for arm in [o for o in scene.objects if o.type == "ARMATURE"]:
            for bone, deg in (("j_shoulder_le", -48.0), ("j_shoulder_ri", 48.0)):
                if bone in arm.pose.bones:
                    stances._turn(arm.pose.bones[bone], "X", deg)
                    bpy.context.view_layer.update()
            stances._follow(bpy.context, arm)
    meshes = [o for o in scene.objects if o.type == "MESH"]
    if not meshes:
        raise RuntimeError("nothing to render")
    bpy.context.view_layer.update()
    lo, hi = _bounds(meshes)
    size = hi - lo
    center = (lo + hi) / 2
    aspect = width / height
    if kind == "character":
        # CoD characters face +X.
        side, width_ = Vector((-1, 0, 0)), size.y      # from the front, whatever the arms do
    else:
        # The barrel runs along the longest horizontal axis; look at the gun from the side.
        along = 0 if size.x >= size.y else 1
        side = Vector((0, 1, 0)) if along == 0 else Vector((-1, 0, 0))
        width_ = size[along]
    dist = max(size) * 3

    cam_data = bpy.data.cameras.new("FAE Thumb")
    cam_data.type = "ORTHO"
    cam_data.ortho_scale = max(width_ * 1.08, size.z * 1.12 * aspect) if aspect >= 1 else \
        max(size.z * 1.06, width_ * 1.1 / aspect)
    cam = bpy.data.objects.new("FAE Thumb", cam_data)
    scene.collection.objects.link(cam)
    cam.location = center - side * dist
    # a camera's up is its local Y (looking along a horizontal line, "Z" rolls the picture 90 degrees)
    cam.rotation_euler = (center - cam.location).to_track_quat("-Z", "Y" if kind == "character" else "Z").to_euler()
    cam_data.clip_end = dist * 3
    scene.camera = cam

    def light(name, energy, direction, size_):
        d = bpy.data.lights.new(name, "SUN")
        d.energy = energy
        d.angle = size_
        o = bpy.data.objects.new(name, d)
        scene.collection.objects.link(o)
        o.rotation_euler = Vector(direction).to_track_quat("-Z", "Y").to_euler()

    light("Key", 2.5, -side + Vector((0.3, 0.3, -0.9)), 0.3)
    light("Rim", 5.0, side + Vector((0, 0, -0.6)), 0.1)
    light("Fill", 1.0, -side + Vector((0, 0, 0.5)), 1.0)
    world = bpy.data.worlds.new("FAE Thumb")
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs[0].default_value = (0.18, 0.19, 0.21, 1)
    bg.inputs[1].default_value = 0.6
    scene.world = world

    r = scene.render
    r.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    r.film_transparent = True
    r.resolution_x, r.resolution_y, r.resolution_percentage = width, height, 100
    r.image_settings.file_format = "PNG"
    r.image_settings.color_mode = "RGBA"
    try:
        scene.view_settings.view_transform = "AgX"
        scene.view_settings.look = "AgX - Medium High Contrast"
    except TypeError:
        pass
    r.filepath = out_png
    bpy.ops.render.render(write_still=True)
    return out_png


def turntable_file(cast_path, out_dir, frames=36, width=960, height=540, camo=""):
    """Renders the weapon spinning around its vertical axis, one PNG per step (0000.png ...), for the
    launcher's 3D view. Uses Eevee when it can (fast), Cycles at a few samples otherwise."""
    import os
    from . import studio as st
    scene = bpy.context.scene
    for o in list(scene.objects):
        bpy.data.objects.remove(o)
    cols, _built = importer.import_cast(bpy.context, cast_path)
    if kind == "character":                 # the bind pose holds the arms up: let them hang
        from . import stances
        for arm in [o for o in scene.objects if o.type == "ARMATURE"]:
            for bone, deg in (("j_shoulder_le", -48.0), ("j_shoulder_ri", 48.0)):
                if bone in arm.pose.bones:
                    stances._turn(arm.pose.bones[bone], "X", deg)
                    bpy.context.view_layer.update()
            stances._follow(bpy.context, arm)
    meshes = [o for o in scene.objects if o.type == "MESH"]
    if not meshes:
        raise RuntimeError("nothing to render")
    if camo:
        from . import apply_named_camo
        for o in scene.objects:
            o.select_set(o in meshes)
        apply_named_camo(bpy.context, camo)
    bpy.context.view_layer.update()
    lo, hi = _bounds(meshes)
    center, size = (lo + hi) / 2, hi - lo
    pivot = bpy.data.objects.new("FAE Turntable", None)
    scene.collection.objects.link(pivot)
    pivot.location = center
    bpy.context.view_layer.update()
    for o in [o for o in scene.objects if o.parent is None and o is not pivot]:
        mw = o.matrix_world.copy()
        o.parent = pivot
        o.matrix_world = mw
    radius = max(size.x, size.y, size.z)
    cam = bpy.data.objects.new("FAE Turntable Camera", bpy.data.cameras.new("FAE Turntable Camera"))
    scene.collection.objects.link(cam)
    cam.data.lens = 50
    dist = radius * 1.9
    cam.location = center + Vector((0, -dist, dist * 0.28))
    cam.rotation_euler = (center - cam.location).to_track_quat("-Z", "Y").to_euler()
    cam.data.clip_start, cam.data.clip_end = radius * 0.01, radius * 20
    scene.camera = cam
    for name, energy, d in (("Key", 5.0, (0.4, 0.6, -0.8)), ("Rim", 7.0, (-0.3, -0.8, -0.4)), ("Fill", 2.0, (-0.6, 0.6, 0.2))):
        l = bpy.data.lights.new(name, "SUN")
        l.energy, l.angle = energy, 0.25
        o = bpy.data.objects.new(name, l)
        scene.collection.objects.link(o)
        o.rotation_euler = Vector(d).to_track_quat("-Z", "Y").to_euler()
    world = bpy.data.worlds.new("FAE Turntable")
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs[0].default_value = (0.2, 0.21, 0.23, 1)
    bg.inputs[1].default_value = 1.0
    scene.world = world
    r = scene.render
    try:
        r.engine = st._engine_eevee()
    except TypeError:
        r.engine = "CYCLES"
    if r.engine == "CYCLES":
        scene.cycles.samples, scene.cycles.use_denoising = 12, True
    r.film_transparent = True
    r.resolution_x, r.resolution_y, r.resolution_percentage = width, height, 100
    r.image_settings.file_format = "PNG"
    r.image_settings.color_mode = "RGBA"
    try:
        scene.view_settings.view_transform = "AgX"
        scene.view_settings.look = "AgX - Medium High Contrast"
    except TypeError:
        pass
    os.makedirs(out_dir, exist_ok=True)
    for i in range(frames):
        pivot.rotation_euler = (0, 0, 2 * math.pi * i / frames)
        r.filepath = os.path.join(out_dir, f"{i:04d}.png")
        bpy.ops.render.render(write_still=True)
        print(f"FAE-FRAME {i + 1}/{frames}", flush=True)
    return out_dir
