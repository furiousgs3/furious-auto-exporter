"""Studio: build a whole first-person scene in one go (arms + weapon + camo + pose + camera + look)
and render it as a still or a video. Used by the launcher through the live link, and by a
background Blender (blender -b) for one-click renders."""
import os
import re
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


# looks lit like Furious (sky + key/rim/fill around the camera): sky, sky strength, exposure, and
# key/rim/fill (strength factor, color)
SKY_LOOKS = {
    "furious": (FURIOUS_HDRI, 1.3, 0.1, ((1.0, None), (1.0, None), (1.0, None))),
    "sunset": ("venice_sunset", 1.0, 0.2, ((0.8, (1.0, 0.72, 0.45)), (1.2, (1.0, 0.6, 0.35)), (1.0, None))),
    "night": ("satara_night", 0.6, -0.2, ((0.25, (0.6, 0.72, 1.0)), (0.9, (0.5, 0.65, 1.0)), (1.0, None))),
    "interior": ("brown_photostudio_02", 1.0, 0.0, ((0.6, (1.0, 0.95, 0.88)), (0.6, None), (1.0, None))),
    "darkstudio": ("", 0.0, 0.3, ((1.0, None), (1.4, (0.85, 0.9, 1.0)), (1.0, None))),
}


def furious_hdri(hdri=FURIOUS_HDRI):
    """A look's HDRI, downloaded by the launcher into its app data folder ('' if missing)."""
    base = os.environ.get("APPDATA") or os.path.expanduser("~/.config")
    folder = os.path.join(base, "FuriousAutoExporter", "hdri")
    if os.path.isdir(folder):
        for name in sorted(os.listdir(folder), reverse=True):
            if name.startswith(hdri) and name.endswith((".hdr", ".exr")):
                return os.path.join(folder, name)
    return ""


CHARACTER_LIGHT = 0.25          # key/rim strength for the whole character (faces burn at full)


def furious_lights(scene, target=None, look="furious"):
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
    tint = SKY_LOOKS.get(look, SKY_LOOKS["furious"])[3]
    for (name, watts, size, color, off), (gain, col) in zip(FURIOUS_LIGHTS, tint):
        obj = bpy.data.objects.get("FAE " + name)
        if obj is None:
            continue
        obj.data.energy, obj.data.size, obj.data.color = watts * k * k * gain, size * k, col or color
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
    if look == "darkstudio":                         # a soft dark-grey backdrop instead of black
        bg.inputs[0].default_value = (0.018, 0.02, 0.024, 1)
        bg.inputs[1].default_value = 1.0
    elif look == "hdri" or look in SKY_LOOKS:
        path = os.path.join(bpy.utils.system_resource("DATAFILES"), "studiolights", "world", "courtyard.exr")
        strength = 1.0
        if look in SKY_LOOKS:
            sky, strength = SKY_LOOKS[look][:2]
            found = furious_hdri(sky)
            path, strength = (found, strength) if found else (path, 1.0)   # no download: Blender's sky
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
    if look in SKY_LOOKS:                            # Filmic High Contrast, exposure 0.1, gamma 0.95
        try:
            vs.view_transform, vs.look = "Filmic", "High Contrast"
            vs.exposure, vs.gamma = SKY_LOOKS[look][2], 0.95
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
    if look in SKY_LOOKS:
        furious_lights(scene, look=look)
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
        if re.search(r"_fire(_ads)?(_last)?\.cast$", str(anim_path)):     # shots: flash and casings
            from . import fire
            _arms, weapon = fpp.find_rigs(ctx)
            if weapon is not None:
                info["shots"] = fire.add_effects(ctx, weapon)
    ctx.scene.camera.data.shift_x, ctx.scene.camera.data.shift_y = shift
    look_and_output(ctx.scene, look, aspect, transparent, quality)
    info.update(scene=ctx.scene.name, camo_materials=camo_done)
    return info


def build_character(context, body_path, head_path, arms_path, weapon_path, anim_path, camo="", look="dark",
                    aspect="4:5", transparent=True, quality="final", angle=35.0, stance="standing"):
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
    body = max((o for o in set(bpy.data.objects) - before if o.type == "ARMATURE" and o not in arms_objs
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
    from . import stances
    stances.apply_stance(ctx, body, stance)           # legs first: the arms follow the chest after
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
    if look in SKY_LOOKS:       # the lights grow with the camera distance; on a face key/rim burn out
        for name in ("Key", "Rim"):
            obj = bpy.data.objects.get("FAE " + name)
            if obj is not None:
                obj.data.energy *= CHARACTER_LIGHT
    if ctx.scene.render.engine == "CYCLES":           # a floor that only takes shadows: no floating
        from . import stances
        soles = (body.matrix_world @ Vector((0, 0, stances._lowest(ctx, body)))).z
        _shadow_floor(ctx, soles)
    return {"bones": n, "weapon": weapon.name, "scene": ctx.scene.name}


def _shadow_floor(context, z):
    me = bpy.data.meshes.new("FAE Shadow Floor")
    r = 20.0
    me.from_pydata([(-r, -r, z), (r, -r, z), (r, r, z), (-r, r, z)], [], [(0, 1, 2, 3)])
    floor = bpy.data.objects.new("FAE Shadow Floor", me)
    context.scene.collection.objects.link(floor)
    floor.is_shadow_catcher = True
    return floor


MAP_LIGHT = 0.6    # studio key/rim/fill strength inside a map (they light only the subject there)
EYE = 1.6     # the map's camera stands this far above the floor (fae.maps SCENE_SCRIPT)


def _find_spot(context, body, base, target, eye, turn, m_eye, lo_z):
    """Where the full character stands in the map: level floor under both feet, the camera's view of the
    body free and room around it. Tries the map camera's own place first, then the character standing on
    that place, then places a few meters around it, each turned step by step. base is the map root's
    matrix now; returns a better one."""
    from mathutils import Matrix, Vector
    import math
    context.view_layer.update()
    dg = context.evaluated_depsgraph_get()
    scene, cam = context.scene, context.scene.camera

    hit_name = [""]

    def ray(a, b):                            # the map's first surface between two points, or None
        a, d = a.copy(), b - a
        left = d.length
        d.normalize()
        for _ in range(64):
            if left <= 0:
                return None
            hit, loc, _n, _i, obj, _m = scene.ray_cast(dg, a, d, distance=left)
            if not hit:
                return None
            if obj.original.library is not None:       # the map is linked, the character is not
                hit_name[0] = obj.name
                return loc
            left -= (loc - a).length + 0.002
            a = loc + d * 0.002
        return None
    pbs = body.pose.bones
    joint = {n: body.matrix_world @ pbs[n].head for n in
             ("j_ball_le", "j_ball_ri", "j_knee_le", "j_knee_ri", "j_mainroot", "j_spine4", "j_head", "j_gun") if n in pbs}
    feet = [joint[n] for n in ("j_ball_le", "j_ball_ri") if n in joint]
    middle = joint.get("j_spine4") or target
    if not feet:
        return base
    frame = [cam.matrix_world @ v for v in cam.data.view_frame(scene=scene)]
    depth = (middle - eye).length
    view = []                                 # a grid over the picture, up to just before the character
    right, _down, left, top = (frame[k] for k in (0, 1, 2, 3))
    for u in (0.0, 0.25, 0.5, 0.75, 1.0):
        for v in (0.0, 0.25, 0.5, 0.75, 1.0):
            d = left + (_down - left) * u + (top - left) * v - eye
            d *= depth * 0.9 / d.length
            if (eye + d).z > lo_z + 0.1:
                view.append(eye + d)
    stand = sum(feet, Vector()) / len(feet)
    best = None
    at_eye, at_feet = Vector((eye.x, eye.y, target.z)), Vector((stand.x, stand.y, target.z))
    places = [(at_eye, Vector()), (at_feet, Vector())]
    for r in (2.5, 5.0, 8.0, 12.0):
        places += [(at_feet, Vector((r * math.cos(k * math.pi / 4), r * math.sin(k * math.pi / 4), 0))) for k in range(8)]

    def score(m, step):
        """(how bad the place is, its root matrix), or None without a floor. Stops once it loses."""
        limit = best[0] if best is not None else 1e9
        here = base @ m.inverted()            # a studio point as it is over the map now
        z, bad = [], abs(step) / 360.0
        for f in feet:
            q = here @ Vector((f.x, f.y, lo_z))
            hit = ray(q + Vector((0, 0, 1.0)), q - Vector((0, 0, 6.0)))
            if hit is None:
                return None
            z.append(hit.z - q.z)
            bad += 0.0 if hit_name[0].startswith("world") else 1.0     # on the ground, not on a prop
        lift = sum(z) / len(z)                # the floor is this far above (below) the soles
        bad += 40.0 * max(0.0, max(z) - min(z) - 0.03)
        here = Matrix.Translation((0, 0, lift)) @ here
        a, c = here @ eye, here @ middle
        for q in joint.values():
            if bad >= limit:
                return None
            bad += 3.0 * (ray(a, here @ (q + (eye - q).normalized() * 0.1)) is not None)
        for q in view:
            if bad >= limit:
                return None
            bad += 1.0 * (ray(a, here @ q) is not None)
        for k in range(8):                    # no wall through the body or the weapon
            if bad >= limit:
                return None
            bad += ray(c, c + Vector((math.cos(k * math.pi / 4), math.sin(k * math.pi / 4), 0)) * 0.45) is not None
        away = Vector((middle.x - eye.x, middle.y - eye.y, 0)).normalized()
        wall = ray(c, here @ (middle + away * 10.0))
        bad += 1.5 * (1 - (wall - c).length / 10.0) if wall is not None else 0.0
        return (bad, Matrix.Translation((0, 0, -lift)) @ m) if bad < limit - 1e-6 else None
    for pivot, off in places:
        for step in (0, 30, -30, 60, -60, 90, -90, 120, -120, 150, -150, 180):
            m = Matrix.Translation(pivot) @ Matrix.Rotation(turn + math.radians(step), 4, "Z") @ Matrix.Translation(-m_eye - off)
            best = score(m, step) or best
        if best is not None and best[0] < 0.9:
            break
    return best[1] if best is not None else base


def place_in_map(context, blend, character=False):
    """Brings a map built by the launcher (<maps>/<code>.blend) into the Studio scene and moves it so the
    subject stands where the map's own camera stands: first person, the map's eye is the Studio camera;
    a full character, the map's floor is under its feet. The map's view direction becomes the Studio
    camera's, so the subject has the open view the map camera picked behind it. Returns the map's name."""
    from mathutils import Matrix, Vector
    import math
    scene = context.scene
    cam = scene.camera
    lo_z = body = None
    if character:                              # the posed soles (bound boxes ignore the pose)
        from . import stances
        bodies = [o for o in scene.objects if o.type == "ARMATURE" and "j_spine4" in o.data.bones]
        if bodies:
            body = max(bodies, key=lambda o: len(o.data.bones))
            lo_z = (body.matrix_world @ Vector((0, 0, stances._lowest(context, body)))).z
        else:
            pts = [o.matrix_world @ Vector(c) for o in scene.objects if o.type == "MESH" for c in o.bound_box]
            lo_z = min(p.z for p in pts) if pts else 0.0
    # a map used before in this Blender is still linked: removing its scene and linking it again crashes
    path = os.path.normcase(os.path.abspath(str(blend)))
    mscene = next((s for s in bpy.data.scenes if s.library is not None and
                   os.path.normcase(os.path.abspath(bpy.path.abspath(s.library.filepath))) == path), None)
    if mscene is None:
        with bpy.data.libraries.load(str(blend), link=True) as (src, dst):
            dst.scenes = src.scenes[:1]
        mscene = dst.scenes[0]
    mcam = mscene.camera
    # the map stays linked and is shown through instances: copying (appending) a map with thousands of
    # collections and textures takes Blender many minutes, linking it takes seconds
    holder = bpy.data.collections.new("FAE Map")
    scene.collection.children.link(holder)
    root = bpy.data.objects.new("FAE Map Root", None)
    holder.objects.link(root)

    def show(coll):
        inst = bpy.data.objects.new("FAE Map " + coll.name, None)
        inst.instance_type, inst.instance_collection = "COLLECTION", coll
        inst.empty_display_size = 0.01
        inst.parent = root
        holder.objects.link(inst)

    def is_off(lc):                           # an instance ignores the view layer's own switches
        return lc.exclude or lc.hide_viewport or lc.collection.hide_render

    def any_off(lc):
        return any(is_off(c) or any_off(c) for c in lc.children)

    def walk(lc):
        if is_off(lc):                        # GrayWolf keeps its source pieces in excluded collections
            return
        objs = [o for o in lc.collection.objects if o is not mcam]
        if len(objs) == len(lc.collection.objects) and not any_off(lc) and lc.collection.library is not None \
                and lc is not mscene.view_layers[0].layer_collection:
            if lc.collection.all_objects:
                show(lc.collection)
            return
        loose = [o for o in objs if o.type != "EMPTY" or o.instance_type != "NONE"]
        if loose:
            part = bpy.data.collections.new("FAE Map " + lc.collection.name)
            for o in loose:
                part.objects.link(o)
            show(part)
        for c in lc.children:
            walk(c)
    walk(mscene.view_layers[0].layer_collection)
    # yaw only: both cameras' headings on the ground
    def world(obj):                          # an appended scene was never evaluated: walk the parents
        mw = obj.matrix_basis.copy()
        p = obj.parent
        while p is not None:
            mw = p.matrix_basis @ obj.matrix_parent_inverse @ mw
            obj, p = p, p.parent
        return mw

    def heading(mw):
        f = mw.to_3x3() @ Vector((0, 0, -1))
        return math.atan2(f.y, f.x)
    mcam_w = world(mcam) if mcam else Matrix.Translation((0, 0, EYE))
    m_eye = mcam_w.translation.copy()
    s_eye = cam.matrix_world.translation.copy()
    turn = heading(cam.matrix_world) - heading(mcam_w)
    rot = Matrix.Rotation(turn, 4, "Z")
    target = s_eye.copy()
    if character:
        target.z = lo_z + EYE
    root.matrix_world = Matrix.Translation(target) @ rot @ Matrix.Translation(-m_eye)
    if body is not None:                      # uneven ground, walls: look for a clear, level place
        root.matrix_world = _find_spot(context, body, root.matrix_world.copy(), target, s_eye, turn, m_eye, lo_z)
    if mscene.world is not None:
        scene.world = mscene.world
    for o in list(scene.objects):          # no studio floor or backdrop inside a map
        if o.name.startswith("FAE Shadow Floor"):
            bpy.data.objects.remove(o)
    # the map's sun and sky light the scene; the studio lights only light the subject (light linking),
    # a little softer, so they leave no bright patch on the map's floor
    map_objs = set(holder.all_objects)
    subject = bpy.data.collections.new("FAE Subject")
    for o in scene.objects:
        if o not in map_objs and o.type in {"MESH", "ARMATURE", "EMPTY", "CURVE"}:
            subject.objects.link(o)
    for name in ("Key", "Rim", "Fill"):
        obj = bpy.data.objects.get("FAE " + name)
        if obj is not None and obj.type == "LIGHT":
            obj.data.energy *= MAP_LIGHT
            if hasattr(obj, "light_linking"):
                obj.light_linking.receiver_collection = subject
    scene.render.film_transparent = False
    vs = scene.view_settings                # the map's light is set for AgX at exposure 0
    vs.view_transform, vs.look, vs.exposure = "AgX", "None", 0.0
    if cam.data.clip_end < 1000:
        cam.data.clip_end = 1000
    return mscene.name


def finish(context, m, video=False):
    """The Studio extras a launcher message asks for, applied to the built scene."""
    from . import extras
    scene = context.scene
    t = m.get("tweak") or {}
    if any(t.get(k) for k in ("forward", "side", "up", "pitch", "yaw", "roll")) or t.get("zoom", 1.0) != 1.0:
        extras.tweak_camera(scene, **{k: float(t[k]) for k in ("forward", "side", "up", "pitch", "yaw", "roll", "zoom")
                                      if k in t})
    if m.get("map"):
        place_in_map(context, m["map"], character=m.get("cmd") == "character")
    fingers = m.get("fingers") or [0, 0]
    extras.curl_fingers(scene, float(fingers[0]), float(fingers[1]))
    if m.get("camo_anim", True) and (video or m.get("camo_anim")):
        extras.animate_camo(scene)


def run(context, m, out_path, video=False):
    """Builds the scene a launcher message describes, applies the extras and renders it."""
    if m["cmd"] == "character":
        build_character(context, m["body"], m.get("head", ""), m["arms"], m["weapon"], m["anim"], camo=m["camo"],
                        look=m["look"], aspect=m["aspect"], transparent=m["transparent"], quality=m["quality"],
                        angle=m.get("angle", 35.0), stance=m.get("stance", "standing"))
    else:
        build(context, m["arms"], m["weapon"], m["anim"], camo=m["camo"], camera=m["camera"], look=m["look"],
              aspect=m["aspect"], transparent=m["transparent"], quality=m["quality"], ads=m.get("ads", False))
    if m.get("compare"):
        return compare_camos(bpy.context, m, out_path, hold=float(m.get("hold", 1.5)))
    finish(bpy.context, m, video)
    return render(bpy.context, out_path, video)


def _effect(strips, name, kind, channel, start, length, a=None, b=None):
    try:                                    # Blender 5: length
        return strips.new_effect(name, kind, channel, start, length=length, input1=a, input2=b)
    except TypeError:                       # Blender 4: frame_end
        kw = {"seq1": a, "seq2": b} if a is not None else {}
        return strips.new_effect(name=name, type=kind, channel=channel, frame_start=start,
                                 frame_end=start + length, **kw)


def compare_camos(context, m, out_path, hold=1.5, fade=0.4, fps=30):
    """One picture of the built scene per camo in m["compare"] ([{"camo", "name"}]), then a video
    that holds each one and cross-fades to the next, with the camo's name at the bottom."""
    from . import apply_named_camo
    scene = context.scene
    finish(context, dict(m, camo_anim=False), False)
    scene.frame_set(scene.frame_start)
    scene.render.film_transparent = False                 # MP4 has no alpha
    folder = os.path.splitext(out_path)[0] + "_frames"
    os.makedirs(folder, exist_ok=True)
    shots = []
    for i, c in enumerate(m["compare"]):
        if c.get("camo") and apply_named_camo(context, c["camo"]) is None:
            print(f"FAE-FAIL {c['camo']}: no textures", flush=True)
            continue
        f = os.path.join(folder, f"{i:02d}.png")
        print(f"FAE-CAMO {i + 1}/{len(m['compare'])} {c.get('name') or c.get('camo')}", flush=True)
        render(context, f, False)
        shots.append((f, c.get("name") or c.get("camo") or "No camo"))
    if not shots:
        raise RuntimeError("None of those camos has textures")
    rx, ry, pct = scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage
    edit = bpy.data.scenes.new("FAE Camo Compare")
    edit.render.resolution_x, edit.render.resolution_y, edit.render.resolution_percentage = rx, ry, pct
    edit.render.fps = fps
    try:
        edit.view_settings.view_transform = "Standard"    # the pictures are already graded
    except TypeError:
        pass
    se = edit.sequence_editor_create()
    strips = se.strips if hasattr(se, "strips") else se.sequences
    step, overlap = int(hold * fps), int(fade * fps)
    prev = None
    for i, (f, name) in enumerate(shots):
        start = 1 + i * step
        im = strips.new_image(f"shot{i}", f, 1 + i % 2, start)
        im.frame_final_duration = step + overlap
        if prev is not None:
            _effect(strips, f"fade{i}", "CROSS", 3, start, overlap, prev, im)
        prev = im
        last = overlap if i == len(shots) - 1 else 0
        t = _effect(strips, f"name{i}", "TEXT", 4, start + (overlap if i else 0), step - (overlap if i else 0) + last)
        t.text = name
        t.font_size = max(24, ry // 13)          # in pixels of the full-size frame
        t.location = (0.5, 0.08)
        t.alignment_x = "CENTER"
        t.use_shadow = True
        if hasattr(t, "use_box"):
            t.use_box, t.box_color = True, (0.055, 0.06, 0.07, 0.75)
    edit.frame_start, edit.frame_end = 1, len(shots) * step + overlap
    return render(_SceneContext(edit), out_path, True)


class _SceneContext:
    """Just enough of a context for render() on a scene other than the window's."""
    def __init__(self, scene):
        self.scene = scene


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
        bpy.ops.render.render(animation=True, scene=scene.name)
    else:
        if hasattr(im, "media_type"):
            im.media_type = "IMAGE"
        im.file_format = "PNG"
        im.color_mode = "RGBA" if scene.render.film_transparent else "RGB"
        scene.render.filepath = out_path
        bpy.ops.render.render(write_still=True, scene=scene.name)
    return out_path
