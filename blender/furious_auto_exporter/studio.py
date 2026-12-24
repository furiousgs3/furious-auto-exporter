"""Studio: build a whole first-person scene in one go (arms + weapon + camo + pose + camera + look)
and render it as a still or a video. Used by the launcher through the live link, and by a
background Blender (blender -b) for one-click renders."""
import os
import bpy
from . import fpp, importer

ASPECTS = {"16:9": (3840, 2160), "9:16": (2160, 3840), "1:1": (2160, 2160), "4:5": (2160, 2700)}

# camera framings for fpp.build_scene: lens (mm), pitch / yaw (degrees), offset from the eye (cm:
# forward, left, up) and lens shift
CAMERAS = {
    # close to the in-game hip view: weapon low on the right, barrel toward the middle
    "game": dict(lens=21.5, pitch=0.0, yaw=0.0, offset=(0.0, 0.0, 0.0), shift=(0.0, 0.0), roll=0.0),
    # thumbnail style: weapon on the right with the barrel up, left half free for a face or title
    "showcase": dict(lens=22.0, pitch=-20.0, yaw=-25.0, offset=(-6.0, 14.0, 10.0), shift=(-0.15, 0.02), roll=-15.0),
}


def _engine_eevee():
    items = {i.identifier for i in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items}
    return "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in items else "BLENDER_EEVEE"


def _world(scene, look):
    world = bpy.data.worlds.get("FAE Studio World") or bpy.data.worlds.new("FAE Studio World")
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    nt.links.new(bg.outputs[0], out.inputs[0])
    if look == "hdri":
        path = os.path.join(bpy.utils.system_resource("DATAFILES"), "studiolights", "world", "courtyard.exr")
        if os.path.isfile(path):
            env = nt.nodes.new("ShaderNodeTexEnvironment")
            env.image = bpy.data.images.load(path, check_existing=True)
            nt.links.new(env.outputs[0], bg.inputs[0])
            bg.inputs[1].default_value = 1.0
        else:
            bg.inputs[0].default_value = (0.4, 0.42, 0.45, 1)
            bg.inputs[1].default_value = 0.6
    else:                                            # "dark": black studio, only the three lights
        bg.inputs[0].default_value = (0, 0, 0, 1)
        bg.inputs[1].default_value = 0.0
    scene.world = world


def _color(scene, look):
    vs = scene.view_settings
    for transform in ("AgX", "Filmic"):
        try:
            vs.view_transform = transform
            break
        except TypeError:
            continue
    for name in ("AgX - Punchy", "AgX - High Contrast", "High Contrast", "Medium High Contrast"):
        try:
            vs.look = name
            break
        except TypeError:
            continue
    vs.exposure = 0.1 if look == "hdri" else 0.0


def look_and_output(scene, look="dark", aspect="16:9", transparent=True, quality="final"):
    _world(scene, look)
    _color(scene, look)
    scene.render.film_transparent = bool(transparent)
    w, h = ASPECTS.get(aspect, ASPECTS["16:9"])
    scene.render.resolution_x, scene.render.resolution_y = w, h
    scene.render.resolution_percentage = 100 if quality == "final" else 50
    cam = scene.camera
    if cam is not None and h > w:
        # tall frames (reels): keep the landscape framing's width so the whole weapon stays in,
        # center it and push it down a little
        cam.data.sensor_fit = "HORIZONTAL"
        cam.data.lens *= 1.3
        _center_on_weapon(scene, cam, w, h)
    if quality == "fast":
        scene.render.engine = _engine_eevee()
    else:
        scene.render.engine = "CYCLES"
        scene.cycles.samples = 256 if quality == "final" else 64
        scene.cycles.use_denoising = True
        _gpu(scene)


def _center_on_weapon(scene, cam, w, h, at=(0.5, 0.45)):
    """Lens shift that puts the middle of the weapon's joints at `at` in the frame."""
    from bpy_extras.object_utils import world_to_camera_view
    _arms, weapon = fpp.find_rigs(bpy.context)
    if weapon is None:
        return
    bpy.context.view_layer.update()
    pts = [weapon.matrix_world @ b.head_local for b in weapon.data.bones]
    mid = sum(pts, pts[0] * 0) / len(pts)
    big = max(w, h)
    cam.data.shift_x = cam.data.shift_y = 0.0
    for _ in range(2):
        uv = world_to_camera_view(scene, cam, mid)
        cam.data.shift_x += (uv.x - at[0]) * w / big
        cam.data.shift_y += (uv.y - at[1]) * h / big


def _gpu(scene):
    """Uses the GPU for Cycles when one is set up (OptiX, then CUDA, HIP, Metal, oneAPI)."""
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
    except KeyError:
        return
    for kind in ("OPTIX", "CUDA", "HIP", "METAL", "ONEAPI"):
        try:
            prefs.compute_device_type = kind
        except TypeError:
            continue
        prefs.get_devices()
        devs = [d for d in prefs.devices if d.type == kind]
        if devs:
            for d in devs:
                d.use = True
            scene.cycles.device = "GPU"
            return
    prefs.compute_device_type = "NONE"


def build(context, arms_path, weapon_path, anim_path, camo="", camera="game", look="dark",
          aspect="16:9", transparent=True, quality="final", ads=False):
    """Imports the arms and weapon (with camo) into a fresh scene, poses them with the animation and
    sets camera, lights and output. Returns a summary dict."""
    from . import apply_named_camo
    scene = bpy.data.scenes.new("FAE Studio")
    if context.window is not None:
        context.window.scene = scene
    else:                                           # background Blender: work in the only scene
        old = context.scene
        for o in list(old.objects):
            bpy.data.objects.remove(o)
        bpy.data.scenes.remove(scene)
        scene = old
    ctx = bpy.context
    importer.import_cast(ctx, arms_path)
    cols, _built = importer.import_cast(ctx, weapon_path)
    camo_done = None
    if camo:
        objs = {o for c in cols for o in c.all_objects}
        for o in ctx.view_layer.objects:
            o.select_set(o in objs)
        camo_done = apply_named_camo(ctx, camo)
    cam = dict(CAMERAS.get(camera, CAMERAS["game"]))
    shift, roll = cam.pop("shift"), cam.pop("roll")
    if ads:
        cam = dict(lens=21.5)
        roll, shift = 0.0, (0.0, 0.0)
    info = fpp.build_scene(ctx, anim_path, roll=roll, ads=ads, **cam)
    ctx.scene.camera.data.shift_x, ctx.scene.camera.data.shift_y = shift
    look_and_output(ctx.scene, look, aspect, transparent, quality)
    info.update(scene=ctx.scene.name, camo_materials=camo_done)
    return info


def render(context, out_path, video=False):
    """Renders the scene camera to out_path: a PNG still, or the animation as an MP4 when video."""
    scene = context.scene
    im = scene.render.image_settings
    if video:
        if hasattr(im, "media_type"):
            im.media_type = "VIDEO"
        im.file_format = "FFMPEG"
        ff = scene.render.ffmpeg
        ff.format, ff.codec = "MPEG4", "H264"
        ff.constant_rate_factor = "HIGH"
        scene.render.film_transparent = False      # MP4 has no alpha
        scene.render.filepath = out_path
        bpy.ops.render.render(animation=True)
    else:
        if hasattr(im, "media_type"):
            im.media_type = "IMAGE"
        im.file_format = "PNG"
        im.color_mode = "RGBA" if scene.render.film_transparent else "RGB"
        scene.render.filepath = out_path
        bpy.ops.render.render(write_still=True)
    return out_path
