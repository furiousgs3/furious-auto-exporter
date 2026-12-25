"""Studio extras on top of a built scene: hand-tuned camera and fingers, animated mastery camos,
and scene presets (lights, sky, color and lens saved from your own scene, re-placed around any
new camera)."""
import json, math, os, re
import bpy
from mathutils import Euler, Matrix, Quaternion, Vector
from . import shader

FINGER = re.compile(r"^j_(index|mid|ring|pinky)_(le|ri)_[123]$")


# -- camera and fingers ------------------------------------------------------------------------
def tweak_camera(scene, forward=0.0, side=0.0, up=0.0, pitch=0.0, yaw=0.0, roll=0.0, zoom=1.0):
    """Moves the scene camera in its own axes (cm: forward, right, up; degrees) and zooms the lens."""
    cam = scene.camera
    if cam is None:
        return
    bpy.context.view_layer.update()
    mw = cam.matrix_world.copy()
    loc, rot, _s = mw.decompose()
    move = rot @ Vector((side, up, -forward)) * 0.01
    turn = Euler((math.radians(pitch), math.radians(-yaw), math.radians(roll)), "XYZ").to_quaternion()
    new = Matrix.Translation(loc + move) @ (rot @ turn).to_matrix().to_4x4()
    if cam.parent is not None:
        cam.matrix_world = new
    else:
        cam.location, cam.rotation_mode = new.to_translation(), "QUATERNION"
        cam.rotation_quaternion = new.to_quaternion()
    if zoom and zoom != 1.0:
        cam.data.lens *= zoom


def curl_fingers(scene, left=0.0, right=0.0):
    """Closes (+) or opens (-) the fingers of the posed arms, in degrees per joint, on every key."""
    amounts = {"le": math.radians(left), "ri": math.radians(right)}
    if not any(amounts.values()):
        return 0
    done = 0
    for arm in [o for o in scene.objects if o.type == "ARMATURE"]:
        ad = arm.animation_data
        act = ad.action if ad else None
        for pb in arm.pose.bones:
            m = FINGER.match(pb.name)
            if not m or not amounts[m.group(2)]:
                continue
            delta = Quaternion((0, 0, 1), amounts[m.group(2)])      # the rig's fingers hinge on local Z
            curves = _quat_curves(act, pb.name) if act else None
            if curves:
                frames = sorted({k.co[0] for c in curves for k in c.keyframe_points})
                for f in frames:
                    q = Quaternion([c.evaluate(f) for c in curves]) @ delta
                    for i, c in enumerate(curves):
                        c.keyframe_points.insert(f, q[i], options={"REPLACE", "FAST"})
                for c in curves:
                    c.update()
            else:
                pb.rotation_mode = "QUATERNION"
                pb.rotation_quaternion = pb.rotation_quaternion @ delta
            done += 1
    return done


def _quat_curves(action, bone):
    path = f'pose.bones["{bone}"].rotation_quaternion'
    curves = []
    for fc in _fcurves(action):
        if fc.data_path == path:
            curves.append(fc)
    curves.sort(key=lambda c: c.array_index)
    return curves if len(curves) == 4 else None


def _fcurves(action):
    """F-curves of an action, old style (action.fcurves) or layered (Blender 4.4+ slots)."""
    if hasattr(action, "fcurves") and len(getattr(action, "fcurves", [])):
        return list(action.fcurves)
    out = []
    for layer in getattr(action, "layers", []):
        for strip in layer.strips:
            for bag in getattr(strip, "channelbags", []):
                out.extend(bag.fcurves)
    return out


# -- animated camo ------------------------------------------------------------------------------
def animate_camo(scene, seconds=3.0, cycles=1.0):
    """Keyframes the mastery camo shimmer (Phase) to loop over the video. Stretches still poses to
    `seconds` so an idle pose still makes a moving clip. Returns False when there is no animated camo."""
    fx = shader.camo_fx_controls()
    phase = fx.get("Phase")
    if phase is None:
        return False
    fps = scene.render.fps or 30
    if scene.frame_end - scene.frame_start < fps:
        scene.frame_end = scene.frame_start + int(seconds * fps) - 1
    g = bpy.data.node_groups[shader.FX_GROUP]
    node = g.nodes["Phase"]
    for frame, value in ((scene.frame_start, 0.0), (scene.frame_end + 1, cycles)):
        node.outputs[0].default_value = value
        node.outputs[0].keyframe_insert("default_value", frame=frame)
    for fc in _fcurves(g.animation_data.action) if g.animation_data and g.animation_data.action else []:
        for k in fc.keyframe_points:
            k.interpolation = "LINEAR"
    return True


# -- presets --------------------------------------------------------------------------------------
def presets_dir():
    base = os.environ.get("APPDATA") or os.path.expanduser("~/.config")
    return os.path.join(base, "FuriousAutoExporter", "presets")


def list_presets():
    d = presets_dir()
    return sorted(f[:-5] for f in os.listdir(d) if f.endswith(".json")) if os.path.isdir(d) else []


def save_preset(context, name):
    """Saves the scene's lights (relative to the camera), world, color and lens as a preset."""
    scene = context.scene
    cam = scene.camera
    if cam is None:
        raise RuntimeError("The scene has no camera")
    safe = re.sub(r'[\\/:*?"<>|]+', "_", name).strip() or "My preset"
    d = presets_dir()
    os.makedirs(d, exist_ok=True)
    inv = cam.matrix_world.inverted()
    lights = [o for o in scene.objects if o.type == "LIGHT" and not o.hide_render]
    data = {"name": name, "lens": cam.data.lens, "shift": [cam.data.shift_x, cam.data.shift_y],
            "view_transform": scene.view_settings.view_transform, "look": scene.view_settings.look,
            "exposure": scene.view_settings.exposure, "gamma": scene.view_settings.gamma,
            "film_transparent": scene.render.film_transparent,
            "lights": [], "world": scene.world.name if scene.world else ""}
    for o in lights:
        l = o.data
        data["lights"].append({"name": o.name, "type": l.type, "energy": l.energy, "color": list(l.color),
                               "size": getattr(l, "size", 0.0), "shape": getattr(l, "shape", ""),
                               "angle": getattr(l, "angle", 0.0), "spot_size": getattr(l, "spot_size", 0.0),
                               "cam_space": [list(r) for r in (inv @ o.matrix_world)]})
    blend = os.path.join(d, safe + ".blend")
    if scene.world:
        bpy.data.libraries.write(blend, {scene.world}, fake_user=True, compress=True)
    with open(os.path.join(d, safe + ".json"), "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1)
    return safe


def apply_preset(context, name, keep_lens=False):
    """Replaces the scene's lights, world and color with a saved preset, placed around the camera."""
    scene = context.scene
    d = presets_dir()
    path = os.path.join(d, name + ".json")
    if not os.path.isfile(path) or scene.camera is None:
        return False
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    cam = scene.camera
    for o in [o for o in scene.objects if o.type == "LIGHT"]:
        bpy.data.objects.remove(o)
    col = bpy.data.collections.get("FAE Preset Lights") or bpy.data.collections.new("FAE Preset Lights")
    if col.name not in scene.collection.children:
        scene.collection.children.link(col)
    cw = cam.matrix_world.copy()
    for spec in data.get("lights", []):
        l = bpy.data.lights.new(spec["name"], spec["type"])
        l.energy, l.color = spec["energy"], spec["color"]
        for k in ("size", "shape", "angle", "spot_size"):
            if spec.get(k) not in (None, "") and hasattr(l, k):
                try:
                    setattr(l, k, spec[k])
                except (TypeError, ValueError):
                    pass
        o = bpy.data.objects.new(spec["name"], l)
        col.objects.link(o)
        o.matrix_world = cw @ Matrix(spec["cam_space"])
    blend = os.path.join(d, name + ".blend")
    if data.get("world") and os.path.isfile(blend):
        with bpy.data.libraries.load(blend, link=False) as (src, dst):
            dst.worlds = [w for w in src.worlds if w == data["world"]]
        if dst.worlds:
            scene.world = dst.worlds[0]
    vs = scene.view_settings
    try:
        vs.view_transform = data.get("view_transform", vs.view_transform)
        vs.look = data.get("look", vs.look)
    except TypeError:
        pass
    vs.exposure, vs.gamma = data.get("exposure", 0.0), data.get("gamma", 1.0)
    if not keep_lens and data.get("lens"):
        cam.data.lens = data["lens"]
        cam.data.shift_x, cam.data.shift_y = data.get("shift", [0.0, 0.0])
    return True
