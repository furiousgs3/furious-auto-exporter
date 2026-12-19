"""Renders a small side-view picture of an imported weapon (the launcher's weapon cards).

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


def render_file(cast_path, out_png, width=768, height=320, samples=24):
    """Imports cast_path into an empty scene and writes a transparent side view to out_png."""
    scene = bpy.context.scene
    for o in list(scene.objects):      # start from an empty scene (keeps the user's add-ons)
        bpy.data.objects.remove(o)
    importer.import_cast(bpy.context, cast_path)
    meshes = [o for o in scene.objects if o.type == "MESH"]
    if not meshes:
        raise RuntimeError("nothing to render")
    bpy.context.view_layer.update()
    lo, hi = _bounds(meshes)
    size = hi - lo
    center = (lo + hi) / 2
    # The barrel runs along the longest horizontal axis; look at the gun from the side.
    along = 0 if size.x >= size.y else 1
    side = Vector((0, 1, 0)) if along == 0 else Vector((-1, 0, 0))
    dist = max(size) * 3

    cam_data = bpy.data.cameras.new("FAE Thumb")
    cam_data.type = "ORTHO"
    aspect = width / height
    cam_data.ortho_scale = max(size[along] * 1.08, size.z * 1.12 * aspect)
    cam = bpy.data.objects.new("FAE Thumb", cam_data)
    scene.collection.objects.link(cam)
    cam.location = center - side * dist
    cam.rotation_euler = (center - cam.location).to_track_quat("-Z", "Z").to_euler()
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
