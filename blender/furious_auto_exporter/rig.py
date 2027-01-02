"""Pose controls for the Studio scene: the game's own bones get shapes you can grab (rings on the
fingers and hands, a box on the weapon), in colors per side, and every other bone is hidden. The
scene opens in Pose Mode on the arms, so a pose is a matter of clicking a ring and rotating (R).
Only shapes and bone visibility change: the rig, its weights and the pose stay the game's."""
import math
import re
import bpy

FINGER = re.compile(r"^j_(thumb|index|mid|ring|pinky)_(le|ri)_\d$")
HAND = re.compile(r"^j_wrist_(le|ri)$")
ARM = re.compile(r"^j_(elbow|shoulder|clavicle)_(le|ri)$")
SPINE = re.compile(r"^j_(spine4|neck|head)$")
GUN = ("j_gun",)
COLOR = {"le": "THEME03", "ri": "THEME01", "gun": "THEME09", "mid": "THEME04"}   # green, red, yellow, blue
WIDGETS = "FAE Widgets"


def _widget_collection(scene):
    col = bpy.data.collections.get(WIDGETS)
    if col is None:
        col = bpy.data.collections.new(WIDGETS)
    if col.name not in scene.collection.children:
        scene.collection.children.link(col)
    col.hide_render = True
    lc = bpy.context.view_layer.layer_collection.children.get(col.name)
    if lc is not None:
        lc.exclude = True
    return col


def _shape(scene, name, verts, edges):
    ob = bpy.data.objects.get(name)
    if ob is not None and ob.type == "MESH":
        return ob
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, edges, [])
    ob = bpy.data.objects.new(name, me)
    _widget_collection(scene).objects.link(ob)
    return ob


def _ring(scene, name, radius, at=0.5, n=24):
    """A ring around the bone (the bone points along Y), at the given point of its length."""
    v = [(radius * math.cos(2 * math.pi * i / n), at, radius * math.sin(2 * math.pi * i / n)) for i in range(n)]
    return _shape(scene, name, v, [(i, (i + 1) % n) for i in range(n)])


def _box(scene, name, s=0.5):
    v = [(x, y, z) for x in (-s, s) for y in (-s, s) for z in (-s, s)]
    e = [(a, b) for a in range(8) for b in range(a + 1, 8) if sum(va != vb for va, vb in zip(v[a], v[b])) == 1]
    return _shape(scene, name, v, e)


def _color(pb, key):
    try:
        pb.color.palette = COLOR[key]
    except (AttributeError, TypeError):                 # Blender before 4.0
        pass


def _segment(bone):
    """(direction, length) from the bone to its child in the bone's own space (cast bones are joints of
    almost no length, so the shapes follow the chain instead); a tip bone continues its parent."""
    from mathutils import Vector
    name = bone.name.lower()
    kids = [c for c in bone.children if (c.head_local - bone.head_local).length > 1e-4
            and not c.name.lower().startswith(("tag_", "j_gun", "j_shield", "j_proc"))]
    # the chain goes on: elbow -> wrist, wrist -> middle finger, a finger -> its next joint
    want = ("j_wrist",) if "elbow" in name else ("j_metamid", "j_mid", "j_metaindex", "j_index") \
        if "wrist" in name else (name.rsplit("_", 1)[0],)
    kids.sort(key=lambda c: next((i for i, w in enumerate(want) if c.name.lower().startswith(w)), 99))
    inv = bone.matrix_local.inverted().to_3x3()
    if kids:
        d = inv @ (kids[0].head_local - bone.head_local)
        return d.normalized(), d.length
    if bone.parent is not None:
        d = inv @ (bone.head_local - bone.parent.head_local)
        if d.length > 1e-4:
            return d.normalized(), d.length * 0.8
    return Vector((0, 1, 0)), 0.0


SIZE = {"finger": 0.45, "hand": 0.55, "arm": 0.3, "spine": 0.5}     # ring radius, share of the segment
FIXED = {"finger": 1.0, "hand": 4.5, "arm": 5.0, "spine": 8.0, "gun": 3.0}  # in the rig's units (cm)


def add_controls(context, armatures=None):
    """Gives the arms / body / weapon armatures of the scene their controls. Returns how many."""
    from mathutils import Vector
    scene = context.scene
    shapes = {k: _ring(scene, "FAE Ring", 1.0, at=0.0) for k in ("finger", "hand", "arm", "spine")}
    shapes["gun"] = _box(scene, "FAE Box Gun", 1.0)
    armatures = armatures or [o for o in scene.objects if o.type == "ARMATURE"]
    count, main = 0, None
    for arm in armatures:
        controls = set()
        eye = scene.camera.matrix_world.translation if scene.camera else None
        for pb in arm.pose.bones:
            n = pb.name.lower()
            # first person: the chest, neck and shoulders sit at the camera and would fill the view
            if (eye is not None and (SPINE.match(n) or n.startswith(("j_clavicle", "j_shoulder")))
                    and ((arm.matrix_world @ pb.head) - eye).length < 0.35):
                continue
            m = re.search(r"_(le|ri)(_\d)?$", n)
            kind = ("finger" if FINGER.match(n) else "hand" if HAND.match(n) else "arm" if ARM.match(n)
                    else "spine" if SPINE.match(n) else "gun" if n in GUN else None)
            if kind is None:
                continue
            pb.custom_shape = shapes[kind]
            pb.use_custom_shape_bone_size = False        # cast bones have almost no length
            d, length = _segment(pb.bone)
            r = max(FIXED[kind], SIZE.get(kind, 0) * length) if kind in ("finger", "arm", "spine") else FIXED[kind]
            pb.custom_shape_scale_xyz = (r, r, r)
            if kind != "gun":                            # a ring around the chain, halfway to the next joint
                pb.custom_shape_rotation_euler = Vector((0, 1, 0)).rotation_difference(d).to_euler()
                pb.custom_shape_translation = d * (length * (0.5 if kind == "finger" else 0.0))
            if hasattr(pb, "custom_shape_wire_width"):  # Blender 4.2+
                pb.custom_shape_wire_width = 2.0
            _color(pb, m.group(1) if m else ("gun" if kind == "gun" else "mid"))
            controls.add(pb.name)
        if not controls:
            continue
        count += len(controls)
        data = arm.data
        if hasattr(data, "collections"):                  # Blender 4+: bone collections
            for c in data.collections:
                c.is_visible = False
            ctl = data.collections.get("FAE Controls") or data.collections.new("FAE Controls")
            rest = data.collections.get("FAE Bones") or data.collections.new("FAE Bones")
            ctl.is_visible, rest.is_visible = True, False
            for b in data.bones:
                (ctl if b.name in controls else rest).assign(b)
        else:
            for b in data.bones:
                b.hide = b.name not in controls
        arm.show_in_front = True
        data.display_type = "OCTAHEDRAL"
        fingers = sum(bool(FINGER.match(b.lower())) for b in controls)
        if main is None or fingers > main[0]:            # pose mode on the rig with the hands
            main = (fingers, arm)
    main = main[1] if main else None
    if main is not None and context.window is not None:
        for o in context.view_layer.objects:
            o.select_set(o is main)
        context.view_layer.objects.active = main
        try:
            bpy.ops.object.mode_set(mode="POSE")
        except RuntimeError:
            pass
    return count
