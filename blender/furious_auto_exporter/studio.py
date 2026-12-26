"""Studio: build a whole first-person scene in one go (arms + weapon + camo + pose + camera + look)
and render it as a still or a video. Used by the launcher through the live link, and by a
background Blender (blender -b) for one-click renders."""
import os
import bpy
from . import fpp, importer, shader

ASPECTS = {"16:9": (3840, 2160), "9:16": (2160, 3840), "1:1": (2160, 2160), "4:5": (2160, 2700)}

# camera framings for fpp.build_scene: lens (mm), pitch / yaw (degrees), offset from the eye (cm:
# forward, left, up) and lens shift
CAMERAS = {
    # close to the in-game hip view: weapon low on the right, barrel toward the middle
    "game": dict(lens=21.5, pitch=0.0, yaw=0.0, offset=(0.0, 0.0, 0.0), shift=(0.0, 0.0), roll=0.0),
    # thumbnail style: weapon on the right with the barrel up, left half free for a face or title
    "showcase": dict(lens=22.0, pitch=-20.0, yaw=-25.0, offset=(-6.0, 14.0, 10.0), shift=(-0.15, 0.02), roll=-15.0),
    # Furious FPP: Arturo's own first-person setup (eye camera, 21 mm, shifted right)
    "furious": dict(lens=21.0, pitch=0.0, yaw=0.0, offset=(0.0, 0.0, 0.0), shift=(0.12, 0.0), roll=0.0),
}

# Furious look: sky HDRI + three area lights, placed in camera space around the weapon.
# Offsets are from the light target in camera axes (x right, y up, z back), for a target 0.495 m away.
FURIOUS_HDRI = "kloofendal_48d_partly_cloudy_puresky"
FURIOUS_LIGHTS = (("Key", 12.0, 0.4, (1.0, 1.0, 1.0), (-0.171, 0.398, 0.354)),
                  ("Rim", 30.0, 0.3, (0.9, 0.85, 1.0), (0.349, 0.201, -0.466)),
                  ("Fill", 0.0, 0.5, (1.0, 1.0, 1.0), (0.361, -0.221, 0.283)))


def furious_hdri():
    """The Furious look's HDRI, downloaded by the launcher into its app data folder ('' if missing)."""
    base = os.environ.get("APPDATA") or os.path.expanduser("~/.config")
    folder = os.path.join(base, "FuriousAutoExporter", "hdri")
    if os.path.isdir(folder):
        for name in sorted(os.listdir(folder), reverse=True):
            if name.startswith(FURIOUS_HDRI) and name.endswith((".hdr", ".exr")):
                return os.path.join(folder, name)
    return ""


CHARACTER_LIGHT = 0.25          # key/rim strength for the whole character (faces burn at full)


def furious_lights(scene, target=None):
    """Moves the FAE key / rim / fill lights to the Furious layout around the camera's subject."""
    from mathutils import Vector
    cam = scene.camera
    aim = bpy.data.objects.get("FAE Light Target")
    if cam is None or aim is None:
        return
    bpy.context.view_layer.update()
    target = Vector(target) if target is not None else aim.matrix_world.translation.copy()
    cam_loc, cam_rot, _s = cam.matrix_world.decompose()
    k = max(0.2, (target - cam_loc).length / 0.495)
    for name, watts, size, color, off in FURIOUS_LIGHTS:
        obj = bpy.data.objects.get("FAE " + name)
        if obj is None:
            continue
        obj.data.energy, obj.data.size, obj.data.color = watts * k * k, size * k, color
        obj.location = target + (cam_rot @ Vector(off)) * k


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
    if look in ("hdri", "furious"):
        path = os.path.join(bpy.utils.system_resource("DATAFILES"), "studiolights", "world", "courtyard.exr")
        strength = 1.0
        if look == "furious":
            path, strength = furious_hdri() or path, 1.3
        if os.path.isfile(path):
            env = nt.nodes.new("ShaderNodeTexEnvironment")
            env.image = bpy.data.images.load(path, check_existing=True)
            nt.links.new(env.outputs[0], bg.inputs[0])
            bg.inputs[1].default_value = strength
        else:
            bg.inputs[0].default_value = (0.4, 0.42, 0.45, 1)
            bg.inputs[1].default_value = 0.6
    else:                                            # "dark": black studio, only the three lights
        bg.inputs[0].default_value = (0, 0, 0, 1)
        bg.inputs[1].default_value = 0.0
    scene.world = world


def _color(scene, look):
    vs = scene.view_settings
    if look == "furious":                            # Filmic High Contrast, exposure 0.1, gamma 0.95
        try:
            vs.view_transform, vs.look = "Filmic", "High Contrast"
            vs.exposure, vs.gamma = 0.1, 0.95
            return
        except TypeError:
            pass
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
    vs.exposure, vs.gamma = (0.1 if look == "hdri" else 0.0), 1.0


def look_and_output(scene, look="dark", aspect="16:9", transparent=True, quality="final", reframe=True):
    preset = look[7:] if look.startswith("preset:") else ""
    _world(scene, "dark" if preset else look)
    _color(scene, "dark" if preset else look)
    if look == "furious":
        furious_lights(scene)
    if preset:
        from . import extras
        extras.apply_preset(bpy.context, preset, keep_lens=not reframe)
    scene.render.film_transparent = bool(transparent)
    w, h = ASPECTS.get(aspect, ASPECTS["16:9"])
    scene.render.resolution_x, scene.render.resolution_y = w, h
    scene.render.resolution_percentage = 100 if quality == "final" else 50
    cam = scene.camera
    if cam is not None and h > w and reframe:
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
            for d in prefs.devices:            # GPU only: letting the CPU join slows the card down
                d.use = d.type == kind
            scene.cycles.device = "GPU"
            if hasattr(scene.cycles, "denoising_use_gpu"):
                scene.cycles.denoising_use_gpu = True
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
    if str(anim_path).startswith(fpp.POSE_PREFIX):  # a saved still pose with its own camera
        info = fpp.build_pose_scene(ctx, str(anim_path)[len(fpp.POSE_PREFIX):])
        shift = info["shift"]
    else:
        info = fpp.build_scene(ctx, anim_path, roll=roll, ads=ads, **cam)
    ctx.scene.camera.data.shift_x, ctx.scene.camera.data.shift_y = shift
    look_and_output(ctx.scene, look, aspect, transparent, quality)
    info.update(scene=ctx.scene.name, camo_materials=camo_done)
    return info


def build_character(context, body_path, head_path, arms_path, weapon_path, anim_path, camo="", look="dark",
                    aspect="4:5", transparent=True, quality="final", angle=35.0):
    """The whole operator holding the weapon: the first-person animation poses the arms rig, and the
    pose is moved onto the body (arms, hands and weapon relative to the chest). Camera in front,
    turned by angle degrees."""
    from mathutils import Matrix, Vector
    import math
    from . import apply_named_camo
    scene = bpy.data.scenes.new("FAE Character")
    if context.window is not None:
        context.window.scene = scene
    else:
        old = context.scene
        for o in list(old.objects):
            bpy.data.objects.remove(o)
        bpy.data.scenes.remove(scene)
        scene = old
    ctx = bpy.context
    before = set(bpy.data.objects)
    importer.import_cast(ctx, arms_path)
    arms_objs = set(bpy.data.objects) - before
    arms = next(o for o in arms_objs if o.type == "ARMATURE")
    importer.import_cast(ctx, body_path)
    if head_path:
        importer.import_cast(ctx, head_path)
    body = max((o for o in bpy.data.objects if o.type == "ARMATURE" and o not in arms_objs
                and "j_spine4" in o.data.bones and "j_gun" in o.data.bones),
               key=lambda o: len(o.data.bones))
    root = bpy.data.objects.new("FAE Character", None)
    ctx.scene.collection.objects.link(root)
    root.scale = (0.01, 0.01, 0.01)                   # centimeters -> meters
    shader.set_skin_scale(bpy.data.objects, 0.01)
    body.parent = root
    cols, _b = importer.import_cast(ctx, weapon_path)
    weapon = next(o for c in cols for o in c.all_objects if o.type == "ARMATURE")
    anim_path = fpp.anim_for_weapon(anim_path, weapon)
    anim, rate = fpp.read_anim(anim_path)
    arm_anim, _pose = fpp.fit_left_hand(arms, weapon, anim, anim_path)
    fpp.apply_anim(arms, arm_anim, rate, name="FAE Arms Pose")
    frames = [f for c in anim.values() for k in c.values() for f in k[1]]
    ctx.scene.frame_start, ctx.scene.frame_end = 1, 1 + int(max(frames or [0]))
    ctx.scene.frame_set(1)
    ctx.view_layer.update()
    n = fpp.transfer_pose(arms, body)
    wroot = next(b for b in weapon.data.bones if b.parent is None)
    fpp.apply_anim(weapon, anim, rate, skip={wroot.name}, name="FAE Weapon Pose")
    world = body.matrix_world @ body.pose.bones["j_gun"].matrix @ wroot.matrix_local.inverted()
    fpp._parent_to_bone(weapon, body, "j_gun", world)
    fpp.tidy_weapon(ctx, weapon, [1 + int(f) for f in frames] or [1])
    if camo:                                          # before the arms go, while every reference is alive
        objs = {o for c in cols for o in c.all_objects}
        for o in ctx.view_layer.objects:
            o.select_set(o in objs)
        apply_named_camo(ctx, camo)
    arms_names = {o.name for o in arms_objs}
    for name in arms_names:                           # the arms rig only lent its pose
        o = bpy.data.objects.get(name)
        if o is not None:
            bpy.data.objects.remove(o)
    ctx.view_layer.update()
    # camera: in front, a little above, turned toward the weapon side, far enough to fit the body
    ctx.view_layer.update()
    pts = [o.matrix_world @ Vector(c) for o in ctx.scene.objects if o.type == "MESH" for c in o.bound_box]
    lo = Vector([min(p[i] for p in pts) for i in range(3)])
    hi = Vector([max(p[i] for p in pts) for i in range(3)])
    target = (lo + hi) / 2
    height = max(0.5, hi.z - lo.z)
    a = math.radians(angle)
    cam = bpy.data.objects.new("FAE Character Camera", bpy.data.cameras.new("FAE Character Camera"))
    ctx.scene.collection.objects.link(cam)
    cam.data.lens = 50
    w, h = ASPECTS.get(aspect, ASPECTS["4:5"])
    half = math.atan(18.0 / 50.0) if h >= w else math.atan(18.0 / 50.0 * h / w)   # vertical half angle
    dist = (height / 2) / math.tan(half) * 1.12
    eye = target + Vector((math.cos(a), -math.sin(a), 0.12)).normalized() * dist
    cam.data.clip_start, cam.data.clip_end = 0.01, dist * 20
    cam.location = eye
    cam.rotation_euler = (target - eye).to_track_quat("-Z", "Y").to_euler()
    ctx.scene.camera = cam
    loc, rot, _s = cam.matrix_world.decompose()
    fpp._lights(ctx, target, loc, rot, scale=3.0)
    look_and_output(ctx.scene, look, aspect, transparent, quality, reframe=False)
    if look == "furious":       # the lights grow with the camera distance; on a face key/rim burn out
        for name in ("Key", "Rim"):
            obj = bpy.data.objects.get("FAE " + name)
            if obj is not None:
                obj.data.energy *= CHARACTER_LIGHT
    return {"bones": n, "weapon": weapon.name, "scene": ctx.scene.name}


def finish(context, m, video=False):
    """The Studio extras a launcher message asks for, applied to the built scene."""
    from . import extras
    scene = context.scene
    t = m.get("tweak") or {}
    if any(t.get(k) for k in ("forward", "side", "up", "pitch", "yaw", "roll")) or t.get("zoom", 1.0) != 1.0:
        extras.tweak_camera(scene, **{k: float(t[k]) for k in ("forward", "side", "up", "pitch", "yaw", "roll", "zoom")
                                      if k in t})
    fingers = m.get("fingers") or [0, 0]
    extras.curl_fingers(scene, float(fingers[0]), float(fingers[1]))
    if m.get("camo_anim", True) and (video or m.get("camo_anim")):
        extras.animate_camo(scene)


def run(context, m, out_path, video=False):
    """Builds the scene a launcher message describes, applies the extras and renders it."""
    if m["cmd"] == "character":
        build_character(context, m["body"], m.get("head", ""), m["arms"], m["weapon"], m["anim"], camo=m["camo"],
                        look=m["look"], aspect=m["aspect"], transparent=m["transparent"], quality=m["quality"],
                        angle=m.get("angle", 35.0))
    else:
        build(context, m["arms"], m["weapon"], m["anim"], camo=m["camo"], camera=m["camera"], look=m["look"],
              aspect=m["aspect"], transparent=m["transparent"], quality=m["quality"], ads=m.get("ads", False))
    finish(bpy.context, m, video)
    return render(bpy.context, out_path, video)


def run_batch(context, jobs, video=False):
    """Renders several scenes in one Blender: jobs = [(message, out_path)]. Prints FAE-DONE per file."""
    done = []
    for i, (m, out) in enumerate(jobs):
        print(f"FAE-JOB {i + 1}/{len(jobs)} {out}", flush=True)
        try:
            run(context, m, out, video)
            done.append(out)
            print(f"FAE-DONE {out}", flush=True)
        except Exception as e:                       # one bad weapon should not stop the series
            print(f"FAE-FAIL {out}: {e}", flush=True)
    return done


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
