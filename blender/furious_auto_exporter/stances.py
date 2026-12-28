"""Body stances for the full character: the legs (and a little of the spine) of an MW4 body rig,
posed by turning bones in armature space, then the body is lowered so the feet stay on the floor.
The arms and the weapon still come from the first-person animation (moved onto the chest later).

MW4 body rigs face +X, with +Y to the character's left and +Z up, in centimeters."""

import math
from mathutils import Matrix, Vector

# label, and per bone (axis, degrees) turns in armature space, applied parent first.
# Around Y: negative swings a leg forward (toward +X). Around X: positive lifts the left leg outward.
STANCES = {
    "standing": ("Standing", []),
    "ready": ("Wide stance", [
        ("j_hip_le", "X", 7), ("j_hip_ri", "X", -7), ("j_hip_le", "Y", -10), ("j_hip_ri", "Y", -4),
        ("j_knee_le", "Y", 16), ("j_knee_ri", "Y", 10), ("j_ankle_le", "Y", -6), ("j_ankle_ri", "Y", -6),
        ("j_spinelower", "Y", 6)]),
    "stride": ("Walking", [
        ("j_hip_le", "Y", -26), ("j_knee_le", "Y", 12), ("j_ankle_le", "Y", 14),
        ("j_hip_ri", "Y", 16), ("j_knee_ri", "Y", 24), ("j_ankle_ri", "Y", -22),
        ("j_spinelower", "Y", 4)]),
    "crouch": ("Crouching", [
        ("j_hip_le", "Y", -78), ("j_hip_ri", "Y", -62), ("j_hip_le", "X", 8), ("j_hip_ri", "X", -10),
        ("j_knee_le", "Y", 118), ("j_knee_ri", "Y", 120), ("j_ankle_le", "Y", -38), ("j_ankle_ri", "Y", -50),
        ("j_spinelower", "Y", 18)]),
    "kneel": ("Kneeling", [
        ("j_hip_le", "Y", -87), ("j_knee_le", "Y", 91), ("j_ankle_le", "Y", -4), ("j_hip_le", "X", 6),
        ("j_hip_ri", "Y", 8), ("j_knee_ri", "Y", 90), ("j_ankle_ri", "Y", -45), ("j_hip_ri", "X", -6),
        ("j_spinelower", "Y", 6)]),
}

_FEET = ("j_ball_le", "j_ball_ri", "j_ankle_le", "j_ankle_ri")
_KNEE_PAD = 5.0     # a knee on the floor sits this far above it (cm)


def _turn(pose_bone, axis, degrees):
    rot = Matrix.Rotation(math.radians(degrees), 4, axis)
    h = pose_bone.matrix.to_translation()
    pose_bone.matrix = Matrix.Translation(h) @ rot @ Matrix.Translation(-h) @ pose_bone.matrix


def apply_stance(context, body, stance, frame=1):
    """Poses the body's legs for the stance and keys them on frame. Returns how many cm it went down."""
    turns = STANCES.get(stance, STANCES["standing"])[1]
    if not turns:
        return 0.0
    pbs = body.pose.bones
    rest_low = _lowest(context, body)
    rest_floor = min(body.data.bones[n].head_local.z for n in _FEET if n in body.data.bones)
    for name, axis, deg in turns:
        if name in pbs:
            _turn(pbs[name], axis, deg)
            context.view_layer.update()
    low = min(pbs[n].head.z for n in _FEET if n in pbs)
    if stance == "kneel":
        low = min(low, min(pbs[n].head.z for n in ("j_knee_le", "j_knee_ri") if n in pbs) - _KNEE_PAD)
    drop = low - rest_floor
    root = pbs.get("j_mainroot")
    if root is not None and abs(drop) > 1e-3:
        root.matrix = Matrix.Translation(Vector((0, 0, -drop))) @ root.matrix
        context.view_layer.update()
    if root is not None and stance != "kneel":       # soles, not joints, on the floor (tilted feet)
        gap = _lowest(context, body) - rest_low
        if abs(gap) > 0.2:
            root.matrix = Matrix.Translation(Vector((0, 0, -gap))) @ root.matrix
            context.view_layer.update()
            drop += gap
    _follow(context, body)
    for pb in pbs:
        if pb.name in {t[0] for t in turns} or pb.name == "j_mainroot":
            pb.keyframe_insert("location", frame=frame)
            pb.keyframe_insert("rotation_quaternion" if pb.rotation_mode == "QUATERNION" else "rotation_euler",
                               frame=frame)
    return round(drop, 1)


def _follow(context, body):
    """Heads (and other parts) were snapped onto the body's rest pose: hang them from the posed bone."""
    from . import fpp
    for child in [c for c in body.children if c.type == "ARMATURE"]:
        root = next((b for b in child.data.bones if b.parent is None), None)
        if root is None or root.name not in body.pose.bones:
            continue
        world = body.matrix_world @ body.pose.bones[root.name].matrix @ root.matrix_local.inverted()
        fpp._parent_to_bone(child, body, root.name, world)
    context.view_layer.update()


def _lowest(context, body):
    """Lowest point of the body's skin as posed now, in armature space (cm)."""
    dg = context.evaluated_depsgraph_get()
    inv = body.matrix_world.inverted()
    low = None
    for o in body.children:
        if o.type != "MESH":
            continue
        ev = o.evaluated_get(dg)
        me = ev.to_mesh()
        m = inv @ o.matrix_world
        z = min((m @ v.co).z for v in me.vertices) if len(me.vertices) else None
        ev.to_mesh_clear()
        if z is not None:
            low = z if low is None else min(low, z)
    return low if low is not None else 0.0
