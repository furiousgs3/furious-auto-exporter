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


# ---- full rig (Rigify) -------------------------------------------------------------------------
# Blender's own Rigify builds the controls (IK/FK arms, finger masters, palm, torso) from a small
# meta-rig that is laid on the game joints as they stand in the Studio pose. The game bones then follow
# the Rigify deform bones, so the scene opens in exactly the Studio pose, ready to pose further.

SIDES = {"le": "L", "ri": "R"}
FINGERS = (("index", "f_index", "palm.01"), ("mid", "f_middle", "palm.02"),
           ("ring", "f_ring", "palm.03"), ("pinky", "f_pinky", "palm.04"))


def _rigify_ready():
    import addon_utils
    for name in ("rigify", "bl_ext.blender_org.rigify"):
        try:
            addon_utils.enable(name, default_set=True)
        except Exception:
            continue
        if hasattr(bpy.types.PoseBone, "rigify_type"):
            return True
    return hasattr(bpy.types.PoseBone, "rigify_type")


def _joints(arm):
    """World positions and matrices of the game joints, as they are posed now."""
    mw = arm.matrix_world
    return {pb.name: mw @ pb.matrix for pb in arm.pose.bones}


def _meta_layout(J):
    """[(name, head, tail, parent, connected, rigify_type, roll_hint)] from the game joints."""
    from mathutils import Vector
    P = {n: m.translation.copy() for n, m in J.items()}
    bones = []

    def add(name, a, b, parent=None, connect=False, kind="", up=None):
        if a is None or b is None or (b - a).length < 1e-5:
            return False
        bones.append((name, a.copy(), b.copy(), parent, connect, kind, up))
        return True
    g = P.get
    # spine: hips to chest, then neck and head
    if "j_neck_3" not in P and "j_neck" in P and "j_head" in P:      # older arms (viewhands_base_iw8)
        P["j_neck_3"] = P.get("j_neck_2") or P["j_neck"].lerp(P["j_head"], 0.5)
    chain = [n for n in ("j_mainroot", "j_spinelower", "j_spineupper", "j_spine4", "j_neck", "j_neck_3", "j_head")
             if n in P]
    if len(chain) == 7 and (P["j_neck_3"] - P["j_neck"]).length > 1e-4:
        head_end = g("j_helmet") or P["j_head"] + Vector((0, 0, 0.15))
        pts = [P[n] for n in chain] + [head_end]
        for i in range(7):
            add("spine" + (f".{i:03d}" if i else ""), pts[i], pts[i + 1], None, False, "", Vector((0, -1, 0)))
    top = "spine.003" if any(b[0] == "spine.003" for b in bones) else None
    for s, S in SIDES.items():
        sh, el, wr = g(f"j_shoulder_{s}"), g(f"j_elbow_{s}"), g(f"j_wrist_{s}")
        if None in (sh, el, wr):
            continue
        mid = g(f"j_mid_{s}_1") or g(f"j_metamid_{s}_1")
        line = (wr - sh).normalized()
        pole = (el - sh) - line * (el - sh).dot(line)          # the elbow's side of the arm
        pole = pole.normalized() if pole.length > 1e-4 else Vector((0, 0, -1))
        add(f"shoulder.{S}", g(f"j_clavicle_{s}"), sh, top, False, "basic.super_copy", Vector((0, 0, 1)))
        add(f"upper_arm.{S}", sh, el, f"shoulder.{S}", False, "limbs.arm", pole)
        add(f"forearm.{S}", el, wr, f"upper_arm.{S}", True, "", pole)
        add(f"hand.{S}", wr, mid or wr + (wr - el).normalized() * 0.08, f"forearm.{S}", True, "", pole)
        # the back of the hand: away from where the (gripping) fingers curl
        dorsal = None
        if g(f"j_mid_{s}_1") is not None and g(f"j_mid_{s}_3") is not None:
            d = (g(f"j_mid_{s}_1") - wr).normalized()
            c = g(f"j_mid_{s}_3") - g(f"j_mid_{s}_1")
            c = c - d * c.dot(d)
            if c.length > 1e-4:
                dorsal = -c.normalized()
        first_palm = True
        for game, rig, palm in FINGERS:
            meta, f1 = g(f"j_meta{game}_{s}_1"), g(f"j_{game}_{s}_1")
            if f1 is None:
                continue
            pname = f"{palm}.{S}"
            if add(pname, meta if meta is not None else wr, f1, f"hand.{S}", False,
                   "limbs.super_palm" if first_palm else "", dorsal):
                first_palm = False
            _finger(add, g, f"j_{game}_{s}", f"{rig}", S, pname, dorsal)
        _finger(add, g, f"j_thumb_{s}", "thumb", S, f"palm.01.{S}", dorsal)
    return bones


def _finger(add, g, game, rig, S, parent, up):
    pts = [g(f"{game}_{i}") for i in (1, 2, 3)]
    if None in pts:
        return
    tip = pts[2] + (pts[2] - pts[1]) * 0.8
    pts.append(tip)
    for i in range(3):
        add(f"{rig}.0{i + 1}.{S}", pts[i], pts[i + 1], parent if i == 0 else f"{rig}.0{i}.{S}", i > 0,
            "limbs.super_finger" if i == 0 else "", up)


# which Rigify deform bone each game joint rides on
def _ride_map():
    m = {"j_mainroot": "spine", "j_spinelower": "spine.001", "j_spineupper": "spine.002",
         "j_spine4": "spine.003", "j_neck": "spine.004", "j_neck_3": "spine.005", "j_head": "spine.006"}
    for s, S in SIDES.items():
        m.update({f"j_clavicle_{s}": f"shoulder.{S}", f"j_shoulder_{s}": f"upper_arm.{S}",
                  f"j_elbow_{s}": f"forearm.{S}", f"j_wrist_{s}": f"hand.{S}"})
        for game, rig, palm in FINGERS:
            m[f"j_meta{game}_{s}_1"] = f"{palm}.{S}"
            for i in (1, 2, 3):
                m[f"j_{game}_{s}_{i}"] = f"{rig}.0{i}.{S}"
        for i in (1, 2, 3):
            m[f"j_thumb_{s}_{i}"] = f"thumb.0{i}.{S}"
    return m


def build_rigify(context, arm):
    """Builds "FAE Rig" for the game armature arm and makes arm follow it. Returns the rig or None."""
    if not _rigify_ready():
        return None
    scene = context.scene
    context.view_layer.update()
    J = _joints(arm)
    layout = _meta_layout(J)
    if not any(b[0].startswith("upper_arm") for b in layout):
        return None
    if context.object is not None and context.object.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    # Rigify's own human meta-rig brings the rig types, bone collections and colors; its bones are
    # moved onto the game joints and the ones the game rig has no joints for (legs, face) go
    scene.cursor.location = (0, 0, 0)
    bpy.ops.object.armature_human_metarig_add()
    meta = context.view_layer.objects.active
    meta.name = "FAE Metarig"
    meta.matrix_world = __import__("mathutils").Matrix.Identity(4)
    bpy.ops.object.mode_set(mode="EDIT")
    eb = meta.data.edit_bones
    keep = {b[0] for b in layout}
    for e in list(eb):
        if e.name not in keep:
            eb.remove(e)
    connected = {e.name for e in eb if e.use_connect}     # the meta-rig's own chains
    for name, a_, b_, parent, connect, _kind, up in layout:
        e = eb.get(name)
        if e is None:
            continue
        e.use_connect = False
    for name, a_, b_, parent, connect, _kind, up in layout:
        e = eb.get(name)
        if e is None:
            continue
        e.head, e.tail = a_, b_
        if up is not None:
            e.align_roll(up)
    for name, a_, b_, parent, connect, _kind, up in layout:
        e = eb.get(name)
        if e is not None and e.parent is not None and name in connected:
            e.parent.tail = e.head                          # hand to finger chains stay loose
            e.use_connect = True
    bpy.ops.object.mode_set(mode="OBJECT")
    for o in context.view_layer.objects:
        o.select_set(o is meta)
    context.view_layer.objects.active = meta
    bpy.ops.pose.rigify_generate()
    rig = next((o for o in scene.objects if o.type == "ARMATURE" and o is not meta
                and o.name.startswith("rig") and o.data.get("rig_id")), None) or context.view_layer.objects.active
    if rig is None or rig is meta:
        return None
    rig.name = "FAE Rig"
    rig.show_in_front = True                          # controls over the hands, like other FPP rigs
    meta.hide_set(True)
    meta.hide_render = True
    _ride(context, arm, rig, J)
    arm.hide_set(True)
    for o in context.view_layer.objects:
        o.select_set(o is rig)
    context.view_layer.objects.active = rig
    try:
        bpy.ops.object.mode_set(mode="POSE")
    except RuntimeError:
        pass
    return rig


def _ride(context, arm, rig, J):
    """For each mapped game joint: a helper bone in the rig, child of the Rigify deform bone, standing
    exactly where the joint stands now; the joint copies its place and turn (its own scale stays)."""
    ride = {g: d for g, d in _ride_map().items() if g in arm.pose.bones}
    inv = rig.matrix_world.inverted()
    for o in context.view_layer.objects:
        o.select_set(o is rig)
    context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    eb = rig.data.edit_bones
    made = {}
    for game, d in ride.items():
        owner = eb.get("DEF-" + d) or eb.get("ORG-" + d)
        if owner is None:
            continue
        h = eb.new("FAE-" + game)
        m = inv @ J[game]
        loc, rot, _s = m.decompose()
        h.head = loc
        h.tail = loc + rot.to_matrix() @ __import__("mathutils").Vector((0, 0.02, 0))
        h.align_roll(rot.to_matrix() @ __import__("mathutils").Vector((0, 0, 1)))
        h.parent, h.use_deform = owner, False
        made[game] = h.name
    bpy.ops.object.mode_set(mode="OBJECT")
    hidden = rig.data.collections.get("FAE Helpers") or rig.data.collections.new("FAE Helpers")
    hidden.is_visible = False
    for name in made.values():
        hidden.assign(rig.data.bones[name])
    for game, helper in made.items():
        pb = arm.pose.bones[game]
        for kind in ("COPY_LOCATION", "COPY_ROTATION"):
            c = pb.constraints.new(kind)
            c.name, c.target, c.subtarget = "FAE " + kind.title(), rig, helper
    context.view_layer.update()


def add_rig(context):
    """First person: a Rigify rig (like the usual CoD FPP rigs) on the arms, or the plain controls
    when Rigify is not available or fails. Returns how many controls the user gets."""
    scene = context.scene
    arms = [o for o in scene.objects if o.type == "ARMATURE" and not o.data.get("rig_id")
            and any(pb.name.startswith("j_index_") for pb in o.pose.bones)
            and not any(c.type in ("COPY_LOCATION", "COPY_ROTATION") and c.subtarget.startswith("FAE-")
                        for pb in o.pose.bones for c in pb.constraints)]
    if len(arms) == 1:
        try:
            rig = build_rigify(context, arms[0])
        except Exception as e:                           # Rigify errors must never lose the scene
            print("FAE: Rigify rig failed, using plain controls:", e)
            rig = None
            if context.object is not None and context.object.mode != "OBJECT":
                bpy.ops.object.mode_set(mode="OBJECT")
            for o in list(scene.objects):
                if o.name.startswith("FAE Metarig") or (o.type == "ARMATURE" and o.data.get("rig_id")
                                                        and not o.name.startswith("FAE Rig")):
                    bpy.data.objects.remove(o)
        if rig is not None:
            eye = scene.camera.matrix_world.translation if scene.camera else None
            if eye is not None:
                # the torso and head controls sit around the camera and would fill the view
                for col in rig.data.collections_all:
                    if col.name.startswith("Torso"):
                        col.is_visible = False
            return sum(1 for b in rig.data.bones if any(c.is_visible for c in b.collections))
    return add_controls(context)
