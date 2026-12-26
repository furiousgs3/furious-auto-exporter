"""First-person scene in one click: viewmodel arms posed by a weapon animation, the weapon in
the hand, a camera on the eye and three lights.

Saluki exports viewmodel animations (vm_p01_ar_mike4_idle.cast) as Cast curves per bone:
  rq  rotation, mode "absolute"  -> the bone's local rotation (in its parent's space)
  tx/ty/tz translation, mode "relative" -> an offset added to the bone's rest local position
The rig is the arms' rig plus the weapon's bones. In it the weapon root j_gun hangs from the
right wrist, and after posing tag_view (the eye) sits at the origin looking down +X.
Models are in centimeters; the scene root scales them to meters so light values feel normal.
"""
import math
import json
import os
import re
import bmesh
import bpy
from mathutils import Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree

from . import castfile, shader

ANIM = 0x6D696E61       # "anim"
CURVE = 0x76727563      # "curv"
ROOT_NAME = "FAE FPP"


def read_anim(path):
    """{bone: {"rq"|"tx"|"ty"|"tz": (mode, [frames], [values])}}, frame rate."""
    bones, rate = {}, 30.0
    for root in castfile.load(path):
        for anim in (c for c in root.children if c.id == ANIM):
            fr = anim.props.get("fr")
            rate = float(fr.values[0]) if fr else rate
            for c in anim.children:
                if c.id != CURVE or "nn" not in c.props:
                    continue
                p = c.props
                kp = p["kp"].values
                frames = list(p["kb"].values) if "kb" in p else [0]
                vals = list(p["kv"].values) if "kv" in p else []
                if kp == "rq":
                    vals = [tuple(vals[i:i + 4]) for i in range(0, len(vals), 4)]
                mode = p["m"].values if "m" in p else "absolute"
                bones.setdefault(p["nn"].values, {})[kp] = (mode, frames, vals)
    return bones, rate


def _sample(curve, frame):
    """Value of a curve at a frame (holds between keys, linear for floats, nlerp for quats)."""
    _mode, frames, vals = curve
    if not vals:
        return None
    if frame <= frames[0] or len(frames) == 1:
        return vals[0]
    for i in range(1, len(frames)):
        if frame <= frames[i]:
            f0, f1 = frames[i - 1], frames[i]
            t = (frame - f0) / max(f1 - f0, 1e-6)
            a, b = vals[i - 1], vals[i]
            if isinstance(a, tuple):
                qa = Quaternion((a[3], a[0], a[1], a[2])); qb = Quaternion((b[3], b[0], b[1], b[2]))
                q = qa.slerp(qb, t)
                return (q.x, q.y, q.z, q.w)
            return a + (b - a) * t
    return vals[-1]


def _rest_local(bone):
    return (bone.parent.matrix_local.inverted() @ bone.matrix_local) if bone.parent else bone.matrix_local.copy()


# MW4 arms (rex_vm_arms_*) carry the torso 22.7 cm under the eye; older viewhands (viewhands_base_iw8)
# 30 cm. The animations are made for MW4's, so older rigs get MW4's rest offset for that bone.
_MW4_REST = {"tag_torso": Vector((-6.2, 0.0, -22.7))}


# The game fits the left hand to each barrel and grip with an extra pose (<weapon>_pose_l_<parts>.cast)
# that it layers on top of every animation. Tokens in the weapon's model names -> pose suffix.
_HAND_PARTS = {"barhvy": ("bar_hvy", "barhvy"), "barlong": ("bar_long", "bar_lng", "barlong"),
               "barshort": ("bar_short", "bar_sht", "barshort"), "gripang": ("gripang", "grip_ang"),
               "gripvert": ("gripvert", "grip_vert")}


def _weapon_names(weapon):
    names = {weapon.name, weapon.data.name}
    for ob in weapon.children_recursive:
        names.add(ob.name)
        if ob.type == "MESH":
            names.add(ob.data.name)
            names.update(m.name for m in ob.data.materials if m)
    return " ".join(names).lower()


# Magazine-specific versions of an animation (<anim>_xmaglrg.cast = drum, <anim>_xmag.cast = long): the plain reload is
# made for the standard magazine, so with a drum the hand closes on air.
_MAG_ANIMS = (("drum", ("drum", "xmaglrg", "xmag")), ("xmag", ("xmag",)), ("smag", ("smag",)))


def anim_for_weapon(anim_path, weapon):
    """The version of the animation made for the weapon's magazine, when it was exported; else the same."""
    if weapon is None or not anim_path.endswith(".cast"):
        return anim_path
    names = _weapon_names(weapon)
    stem = anim_path[:-5]
    if "_drum" in names:
        # a tactical reload carries the old and the new drum in one hand: two 9 cm drums 7 cm apart
        # overlap and look glued to the glove. The empty reload drops the old one first (one at a time).
        m = re.search(r"_reload(_fast)?(_xmaglrg)?$", stem)
        if m:
            empty = stem[:m.start()] + "_reload_empty" + (m.group(1) or "") + "_xmaglrg.cast"
            if os.path.isfile(empty):
                return empty
    for token, suffixes in _MAG_ANIMS:
        if f"_{token}" in names:
            for suf in suffixes:
                if stem.endswith("_" + suf):
                    return anim_path
                if os.path.isfile(f"{stem}_{suf}.cast"):
                    return f"{stem}_{suf}.cast"
            break
    return anim_path


def hand_pose_file(anim_path, weapon):
    """The left-hand pose that fits the weapon's barrel/grip, next to the animation, or None."""
    folder, base = os.path.split(anim_path)
    try:
        files = [f for f in os.listdir(folder) if "_pose_l" in f and f.endswith(".cast")]
    except OSError:
        return None
    files = [f for f in files if base.startswith(f.split("_pose_l")[0] + "_")]
    names = _weapon_names(weapon)
    have = {k for k, toks in _HAND_PARTS.items() if any(t in names for t in toks)}
    best, score = None, 0
    for f in files:
        parts = [p for p in f[:-5].split("_pose_l")[1].split("_") if p]
        if parts and set(parts) <= have and len(parts) > score:
            best, score = f, len(parts)
    return os.path.join(folder, best) if best else None


def _anim_matrix(arm, anim, name, frame):
    """A bone's matrix in armature space at a frame of an animation, without touching the scene."""
    m, bone = Matrix(), arm.data.bones[name]
    while bone is not None:
        loc, rot, _ = _rest_local(bone).decompose()
        curves = anim.get(bone.name, {})
        if curves and bone.name in _MW4_REST:
            loc = _MW4_REST[bone.name].copy()
        if curves.get("rq") and curves["rq"][2]:
            x, y, z, w = _sample(curves["rq"], frame)
            rot = Quaternion((w, x, y, z))
        for i, k in enumerate(("tx", "ty", "tz")):
            if curves.get(k) and curves[k][2]:
                v = _sample(curves[k], frame)
                loc[i] = v if curves[k][0] == "absolute" else loc[i] + v
        m = Matrix.LocRotScale(loc, rot, None) @ m
        bone = bone.parent
    return m


def hold_weights(arms, anim, anim_path):
    """How much the left hand is on its hold, per frame: 1 within 2 cm of where the idle keeps it on
    the gun, 0 from 10 cm away (hand on the magazine or the bolt), smooth in between."""
    last = int(max([f for c in anim.values() for k in c.values() for f in k[1]] or [0]))
    wrist, hand = "j_wrist_le", "j_gun" if "j_gun" in arms.data.bones else "tag_weapon_right"
    if wrist not in arms.data.bones or hand not in arms.data.bones:
        return [1.0] * (last + 1)

    def hold(a, f):
        return (_anim_matrix(arms, a, hand, f).inverted() @ _anim_matrix(arms, a, wrist, f)).to_translation()

    folder, base = os.path.split(anim_path)
    idle = None
    for f in sorted(os.listdir(folder)):
        for end in ("_idle.cast", "_idle_non_loop.cast"):
            if f.endswith(end) and base.startswith(f[:-len(end)] + "_"):
                idle = os.path.join(folder, f)
    rest = hold(read_anim(idle)[0] if idle else anim, 0)
    out = []
    for f in range(last + 1):
        t = min(1.0, max(0.0, ((hold(anim, f) - rest).length - 2.0) / 8.0))
        out.append(1.0 - t * t * (3.0 - 2.0 * t))
    return out


def layer_pose(anim, extra, weights=(1.0,)):
    """Adds a pose on top of an animation (rotation = animation @ pose, offsets summed), scaled by
    a weight per frame."""
    out = dict(anim)
    frames = list(range(len(weights)))
    for bone, curves in extra.items():
        if bone not in anim:
            continue
        base = dict(anim[bone])
        if "rq" in curves and "rq" in base:
            x, y, z, w = _sample(curves["rq"], 0)
            c = Quaternion((w, x, y, z))
            vals = []
            for f in frames:
                bx, by, bz, bw = _sample(base["rq"], f)
                q = Quaternion((bw, bx, by, bz)) @ Quaternion().slerp(c, weights[f])
                vals.append((q.x, q.y, q.z, q.w))
            base["rq"] = (base["rq"][0], frames, vals)
        for k in ("tx", "ty", "tz"):
            if k in curves and k in base:
                d = _sample(curves[k], 0)
                base[k] = (base[k][0], frames, [_sample(base[k], f) + d * weights[f] for f in frames])
        out[bone] = base
    return out


def fit_left_hand(arms, weapon, anim, anim_path):
    """The animation with the game's left-hand pose for this weapon's barrel/grip on top, and that
    pose's path (None when the weapon has none)."""
    path = hand_pose_file(anim_path, weapon) if weapon is not None else None
    if not path:
        return anim, None
    return layer_pose(anim, read_anim(path)[0], hold_weights(arms, anim, anim_path)), path


def apply_anim(arm_obj, anim, rate=30.0, skip=(), name="FAE Pose"):
    """Keys the animation on the armature's pose bones that it has. Returns how many bones moved."""
    act = bpy.data.actions.new(name)
    arm_obj.animation_data_create()
    arm_obj.animation_data.action = act
    moved = 0
    for pb in arm_obj.pose.bones:
        curves = anim.get(pb.name)
        if not curves or pb.name in skip:
            continue
        rest = _rest_local(pb.bone)
        r_loc, r_rot, _ = rest.decompose()
        if pb.name in _MW4_REST:
            r_loc = _MW4_REST[pb.name].copy()
        frames = sorted({f for c in curves.values() for f in c[1]})
        pb.rotation_mode = "QUATERNION"
        for f in frames:
            rot = r_rot
            if "rq" in curves:
                x, y, z, w = _sample(curves["rq"], f)
                rot = Quaternion((w, x, y, z))
            loc = r_loc.copy()
            for i, k in enumerate(("tx", "ty", "tz")):
                if k in curves:
                    v = _sample(curves[k], f)
                    loc[i] = (r_loc[i] + v) if curves[k][0] != "absolute" else v
            basis = rest.inverted() @ Matrix.LocRotScale(loc, rot, None)
            b_loc, b_rot, _ = basis.decompose()
            pb.location, pb.rotation_quaternion = b_loc, b_rot
            frame = 1 + f
            pb.keyframe_insert("location", frame=frame, group=pb.name)
            pb.keyframe_insert("rotation_quaternion", frame=frame, group=pb.name)
        moved += 1
    return moved


_FINGERS = ("wrist", "meta", "index", "mid", "ring", "pinky", "thumb", "webbing", "knuckle", "palm")


def _weapon_bvh(depsgraph, weapon):
    bm = bmesh.new()
    for o in weapon.children_recursive:
        if o.type != "MESH":
            continue
        ev = o.evaluated_get(depsgraph)
        me = ev.to_mesh()
        me.transform(o.matrix_world)
        bm.from_mesh(me)
        ev.to_mesh_clear()
    tree = BVHTree.FromBMesh(bm)
    bm.free()
    return tree


def _hand_points(depsgraph, arms, side):
    """World positions of the vertices that mostly follow one hand (wrist and fingers)."""
    pts = []
    for o in arms.children:
        if o.type != "MESH":
            continue
        idx = {g.index for g in o.vertex_groups
               if "_" + side + "_" in g.name + "_" and "twist" not in g.name
               and not g.name.startswith("tag_") and any(f in g.name for f in _FINGERS)}
        if not idx:
            continue
        ev = o.evaluated_get(depsgraph)
        me = ev.to_mesh()
        for v, ev_v in zip(o.data.vertices, me.vertices):
            if sum(g.weight for g in v.groups if g.group in idx) > 0.5:
                pts.append(o.matrix_world @ ev_v.co)
        ev.to_mesh_clear()
    return pts


def _depth(tree, pts, d):
    """How far the points (moved by d) sink into the weapon: (count inside, summed depth)."""
    n, total = 0, 0.0
    for p in pts:
        q = p + d
        loc, nor, _i, dist = tree.find_nearest(q, 0.05)
        if loc is not None and nor.dot(q - loc) < 0:
            n, total = n + 1, total + dist
    return n, total


def _finger_points(depsgraph, arms, bones):
    """World positions of the vertices that mostly follow the given finger bones."""
    pts = []
    for o in arms.children:
        if o.type != "MESH":
            continue
        idx = {g.index for g in o.vertex_groups if g.name in bones}
        if not idx:
            continue
        ev = o.evaluated_get(depsgraph)
        me = ev.to_mesh()
        for v, ev_v in zip(o.data.vertices, me.vertices):
            if sum(g.weight for g in v.groups if g.group in idx) > 0.5:
                pts.append(o.matrix_world @ ev_v.co)
        ev.to_mesh_clear()
    return pts


def settle_grip(context, arms, weapon, max_push=0.012):
    """The pose is made for a pistol grip; a thicker grip (a rifle stock wrist) sinks into the right
    palm. Moves the weapon square to its barrel by the smallest step that frees the hand.
    Returns the centimeters moved."""
    depsgraph = context.evaluated_depsgraph_get()
    tree = _weapon_bvh(depsgraph, weapon)
    pts = _hand_points(depsgraph, arms, "ri")
    if tree is None or not pts:
        return 0.0
    n0, cost0 = _depth(tree, pts, Vector())
    if n0 <= 5 or cost0 / n0 < 0.003:      # the grip it was made for: skin only touching
        return 0.0
    fwd = (weapon.matrix_world.to_quaternion() @ Vector((1, 0, 0))).normalized()
    up = Vector((0, 0, 1)) - fwd * fwd.z
    up.normalize()
    left = fwd.cross(up)
    dirs = [math.cos(t) * left + math.sin(t) * up for t in (math.radians(a) for a in range(0, 360, 30))]
    price = cost0 * 0.15 / 0.005
    best = (Vector(), cost0)
    for i in range(1, 7):
        r = max_push * i / 6
        for d in dirs:
            _n, cost = _depth(tree, pts, d * r)
            if cost + price * r < best[1] + price * best[0].length:
                best = (d * r, cost)
    if best[0].length == 0:
        return 0.0
    weapon.matrix_world = Matrix.Translation(-best[0]) @ weapon.matrix_world   # the hand moves by d = weapon by -d
    context.view_layer.update()
    return round(best[0].length * 100, 2)


def relax_fingers(context, arms, weapon, side="ri", frame=1, step=3.0, max_open=30.0, tolerance=0.0015):
    """Opens the fingers that sink into the weapon (a thick stock wrist instead of a pistol grip), a few
    degrees at a time around the joint's bending axis, until they rest on the surface. Keys the result."""
    dg = context.evaluated_depsgraph_get()
    tree = _weapon_bvh(dg, weapon)
    if tree is None:
        return {}
    opened = {}
    for finger in ("index", "mid", "ring", "pinky", "thumb"):
        if finger == "thumb":                       # only a little: a wide-open thumb reads as broken
            max_open = min(max_open, 12.0)
        joints = [f"j_{finger}_{side}_{i}" for i in (1, 2, 3) if f"j_{finger}_{side}_{i}" in arms.pose.bones]
        if not joints:
            continue
        def score():
            context.view_layer.update()
            pts = _finger_points(context.evaluated_depsgraph_get(), arms, set(joints))
            n, t = _depth(tree, pts, Vector())
            return (t / n if n else 0.0), n
        depth, n = score()
        if depth <= tolerance or n < 3:
            continue
        moves = [Quaternion((0, 0, 1), math.radians(step * sg)) for sg in (1, -1)]
        total = 0.0
        while total < max_open and depth > tolerance and n >= 3:
            best = None
            for q in moves:
                for j in joints[:2]:
                    pb = arms.pose.bones[j]
                    pb.rotation_mode = "QUATERNION"
                    pb.rotation_quaternion = pb.rotation_quaternion @ q
                d2, n2 = score()
                if best is None or d2 * n2 < best[1] * best[2]:
                    best = (q, d2, n2)
                for j in joints[:2]:
                    pb = arms.pose.bones[j]
                    pb.rotation_quaternion = pb.rotation_quaternion @ q.inverted()
            q, d2, n2 = best
            if d2 * n2 >= depth * n:
                break
            for j in joints[:2]:
                pb = arms.pose.bones[j]
                pb.rotation_quaternion = pb.rotation_quaternion @ q
            moves = [q]                 # keep opening the same way
            total, depth, n = total + step, d2, n2
        if total:
            opened[finger] = total
            for j in joints[:2]:
                arms.pose.bones[j].keyframe_insert("rotation_quaternion", frame=frame)
    context.view_layer.update()
    return opened


def fit_grip(context, arms, weapon, max_pitch=40.0, step=4.0):
    """The pose holds a pistol grip; a rifle stock wrist (PPSH-41...) sits at another angle behind the
    trigger. Turns the weapon around its trigger (and nudges it up or down) to the place where the
    right hand's fingers rest on it without going in. Returns (degrees, centimeters) moved."""
    trig = weapon.pose.bones.get("j_trigger")
    dg = context.evaluated_depsgraph_get()
    tree = _weapon_bvh(dg, weapon)
    if trig is None or tree is None:
        return 0.0, 0.0
    curl = {f"j_{f}_ri_{i}" for f in ("mid", "ring", "pinky") for i in (2, 3)}
    fingers = _finger_points(dg, arms, curl)
    palm = _hand_points(dg, arms, "ri")
    if not fingers or not palm:
        return 0.0, 0.0
    fingers, palm = fingers[::3], palm[::4]
    pivot = (weapon.matrix_world @ trig.matrix).to_translation()
    axis = (weapon.matrix_world.to_quaternion() @ Vector((0, 1, 0))).normalized()
    up = (weapon.matrix_world.to_quaternion() @ Vector((0, 0, 1))).normalized()

    def move(deg, cm):
        return (Matrix.Translation(up * cm / 100) @ Matrix.Translation(pivot)
                @ Matrix.Rotation(math.radians(deg), 4, axis) @ Matrix.Translation(-pivot))

    def cost(m):
        inv = m.inverted()                          # moving the weapon = moving the hand the other way
        pen = 0.0
        for p in palm:
            q = inv @ p
            loc, nor, _i, d = tree.find_nearest(q, 0.05)
            if loc is not None and nor.dot(q - loc) < 0:
                pen += d
        rest = sum(min(tree.find_nearest(inv @ p, 0.05)[3] or 0.05, 0.05) for p in fingers)
        return pen * 40 / len(palm) + rest / len(fingers)

    base = cost(Matrix())
    best = (base, 0.0, 0.0)
    n = int(max_pitch / step)
    for i in range(-n, n + 1):
        for cm in (-1.5, -0.75, 0.0, 0.75, 1.5):
            c = cost(move(i * step, cm))
            if c < best[0]:
                best = (c, i * step, cm)
    if best[0] > base * 0.7:                        # the grip it was made for: leave it
        return 0.0, 0.0
    weapon.matrix_world = move(best[1], best[2]) @ weapon.matrix_world
    context.view_layer.update()
    return best[1], best[2]


# where the index fingertip sits on a pistol grip (M4A1 with FPP by Furious), in j_trigger's space (cm)
TRIGGER_TIP = Vector((1.6, 0.8, -2.0))


def place_index(context, arms, weapon, side="ri", reach=0.0, step=4.0, frame=1):
    """Turns the index finger (knuckle and middle joint) so its tip rests on the trigger blade where it
    does on a pistol grip, without going into the trigger or its guard. Keys the result."""
    trig = weapon.pose.bones.get("j_trigger")
    joints = [f"j_index_{side}_{i}" for i in (1, 2, 3) if f"j_index_{side}_{i}" in arms.pose.bones]
    dg = context.evaluated_depsgraph_get()
    tree = _weapon_bvh(dg, weapon)
    if trig is None or len(joints) < 3 or tree is None:
        return None
    target = weapon.matrix_world @ trig.matrix @ TRIGGER_TIP
    pb1, pb2 = arms.pose.bones[joints[0]], arms.pose.bones[joints[1]]
    for pb in (pb1, pb2):
        pb.rotation_mode = "QUATERNION"
    s1, s2 = pb1.rotation_quaternion.copy(), pb2.rotation_quaternion.copy()

    def cost():
        context.view_layer.update()
        g = context.evaluated_depsgraph_get()
        tip = _finger_points(g, arms, {joints[2]})
        if not tip:
            return 1e9
        mid = sum(tip, Vector()) / len(tip)
        n, depth = _depth(tree, tip + _finger_points(g, arms, {joints[1]}), Vector())
        return abs((mid - target).length - reach) + n * 0.0015 + depth * 20 / len(tip)

    best = (cost(), s1, s2)
    for curl in range(-6, 9):
        for spread in range(-6, 7):
            for bend in (-2, 0, 2, 4, 6):
                pb1.rotation_quaternion = (s1 @ Quaternion((0, 0, 1), math.radians(curl * step))
                                           @ Quaternion((1, 0, 0), math.radians(spread * step))
                                           @ Quaternion((0, 1, 0), math.radians(spread * step * 0.5)))
                pb2.rotation_quaternion = s2 @ Quaternion((0, 0, 1), math.radians(bend * step))
                c = cost()
                if c < best[0]:
                    best = (c, pb1.rotation_quaternion.copy(), pb2.rotation_quaternion.copy())
    pb1.rotation_quaternion, pb2.rotation_quaternion = best[1], best[2]
    for pb in (pb1, pb2):
        pb.keyframe_insert("rotation_quaternion", frame=frame)
    context.view_layer.update()
    return best[0]


def close_fingers(context, arms, weapon, side="ri", frame=1, step=3.0, max_close=60.0, gap=0.003):
    """Curls the fingers that float off the weapon (a slim stock wrist instead of a pistol grip) until
    they touch it without going in. Keys the result. Returns {finger: degrees}."""
    dg = context.evaluated_depsgraph_get()
    tree = _weapon_bvh(dg, weapon)
    if tree is None:
        return {}
    closed = {}
    for finger in ("mid", "ring", "pinky"):
        joints = [f"j_{finger}_{side}_{i}" for i in (1, 2, 3) if f"j_{finger}_{side}_{i}" in arms.pose.bones]
        if not joints:
            continue

        def state():
            context.view_layer.update()
            pts = _finger_points(context.evaluated_depsgraph_get(), arms, set(joints))
            if not pts:
                return 1.0, 0
            dist = min(tree.find_nearest(p, 1.0)[3] or 1.0 for p in pts)
            return dist, _depth(tree, pts, Vector())[0]

        def turn(q):
            for j in joints:
                pb = arms.pose.bones[j]
                pb.rotation_mode = "QUATERNION"
                pb.rotation_quaternion = pb.rotation_quaternion @ q

        dist, inside = state()
        if dist <= gap or inside:
            continue
        # closing is the turn that brings the finger nearer the weapon
        q = Quaternion((0, 0, 1), math.radians(step))
        turn(q)
        d_plus, _n = state()
        turn(q.inverted())
        if d_plus > dist:
            q = q.inverted()
        total = 0.0
        while total < max_close:
            turn(q)
            d2, n2 = state()
            if n2 >= 3:                 # went in: one step back and stop
                turn(q.inverted())
                break
            total += step
            if d2 <= gap:
                break
        if total:
            closed[finger] = total
            for j in joints:
                arms.pose.bones[j].keyframe_insert("rotation_quaternion", frame=frame)
    context.view_layer.update()
    return closed


def _two_bone_ik(arms, upper, lower, end, target, rotation=None):
    """Moves the end bone's head to target (armature space) by turning upper and lower in the plane
    the arm already bends in; the end bone keeps its orientation."""
    pu, pl, pe = (arms.pose.bones[n] for n in (upper, lower, end))
    keep = pe.matrix.copy()
    s, e, w = pu.head.copy(), pl.head.copy(), pe.head.copy()
    a, b = (e - s).length, (w - e).length
    c = min((target - s).length, a + b - 1e-4)
    axis = (target - s).normalized()
    bend = ((e - s) - axis * (e - s).dot(axis))
    bend = bend.normalized() if bend.length > 1e-6 else (w - s).cross(axis).normalized()
    cos_a = max(-1.0, min(1.0, (a * a + c * c - b * b) / (2 * a * c)))
    e_new = s + axis * (a * cos_a) + bend * (a * math.sqrt(max(0.0, 1 - cos_a * cos_a)))
    r1 = (e - s).rotation_difference(e_new - s).to_matrix().to_4x4()
    pivot = Matrix.Translation(s) @ r1 @ Matrix.Translation(-s)
    pu.matrix = pivot @ pu.matrix
    bpy.context.view_layer.update()
    w1 = pe.head.copy()
    r2 = (w1 - e_new).rotation_difference(target - e_new).to_matrix().to_4x4()
    pivot = Matrix.Translation(e_new) @ r2 @ Matrix.Translation(-e_new)
    pl.matrix = pivot @ pl.matrix
    bpy.context.view_layer.update()
    pe.matrix = Matrix.LocRotScale(target, rotation or keep.to_quaternion(), keep.to_scale())
    bpy.context.view_layer.update()


def settle_hands(context, arms, weapon, frame=1, max_push=0.03):
    """Pushes the left hand out of the weapon by the smallest move that stops it sinking in (the
    animation is made for the default barrel and grip; other attachments are thicker), keyed on
    frame. Distances are in world meters. Returns {side: centimeters moved}."""
    depsgraph = context.evaluated_depsgraph_get()
    tree = _weapon_bvh(depsgraph, weapon)
    fwd = (weapon.matrix_world.to_quaternion() @ Vector((1, 0, 0))).normalized()
    to_arm = arms.matrix_world.inverted()
    moved = {}
    for side in ("le",):        # the weapon hangs from the right hand, so only the left one moves
        names = ("j_shoulder_" + side, "j_elbow_" + side, "j_wrist_" + side)
        if not all(n in arms.pose.bones for n in names):
            continue
        pts = _hand_points(depsgraph, arms, side)
        if not pts:
            continue
        n0, cost0 = _depth(tree, pts, Vector())
        if n0 <= 2:
            continue
        # directions square to the barrel at growing distances; keep the move that leaves the least
        # skin inside, with a small price per centimeter so the hand moves no more than it needs
        up = Vector((0, 0, 1)) - fwd * fwd.z
        up.normalize()
        left = fwd.cross(up)
        dirs = [math.cos(t) * left + math.sin(t) * up
                for t in (math.radians(a) for a in range(0, 360, 20))]
        price = cost0 * 0.15 / 0.01            # 1 cm costs 15% of the starting overlap
        best = (Vector(), cost0)
        steps = 12
        for i in range(1, steps + 1):
            r = max_push * i / steps
            for d in dirs:
                _n, cost = _depth(tree, pts, d * r)
                if cost + price * r < best[1] + price * best[0].length:
                    best = (d * r, cost)
        if best[0].length == 0:
            continue
        wrist = arms.matrix_world @ arms.pose.bones[names[2]].head
        _two_bone_ik(arms, *names, to_arm @ (wrist + best[0]))
        for n in names:
            pb = arms.pose.bones[n]
            pb.keyframe_insert("location", frame=frame, group=n)
            pb.keyframe_insert("rotation_quaternion", frame=frame, group=n)
        moved[side] = round(best[0].length * 100, 2)
    return moved


def transfer_pose(src, dst, root="j_spine4"):
    """Poses dst like src below the root bone: every bone of dst's root subtree that src also has gets
    src's transform relative to the root. Moves a first-person pose (arms, hands, j_gun) onto a full
    body skeleton. Returns how many bones were set."""
    if root not in src.pose.bones or root not in dst.pose.bones:
        return 0
    s_root = src.pose.bones[root].matrix.copy()
    d_root = dst.pose.bones[root].matrix.copy()
    to_dst = d_root @ s_root.inverted()
    done = 0

    def walk(pb):
        nonlocal done
        for child in pb.children:
            other = src.pose.bones.get(child.name)
            if other is not None:
                m = to_dst @ other.matrix
                child.matrix = Matrix.LocRotScale(child.matrix.to_translation() if child.name.startswith("j_proc")
                                                  else m.to_translation(), m.to_quaternion(), None)
                bpy.context.view_layer.update()
                done += 1
            walk(child)
    walk(dst.pose.bones[root])
    return done


def find_rigs(context):
    """(arms, weapon) armatures in the scene: arms have tag_view and a right wrist; the weapon's
    root bone is j_gun."""
    arms = weapon = None
    for o in context.scene.objects:
        if o.type != "ARMATURE":
            continue
        bones = o.data.bones
        if "tag_view" in bones and ("j_wrist_ri" in bones or "j_wrist_le" in bones):
            arms = arms or o
        else:
            root = next((b for b in bones if b.parent is None), None)
            if root and root.name == "j_gun":
                weapon = o if weapon is None or o.name > weapon.name else weapon
    return arms, weapon


def _parent_to_bone(obj, arm, bone, world):
    obj.parent = arm
    obj.parent_type = "BONE"
    obj.parent_bone = bone
    bpy.context.view_layer.update()
    obj.matrix_world = world


# camera looks down its -Z with +Y up; CoD's view bone looks down +X with +Z up
_CAM_FROM_VIEW = Matrix(((0, 0, -1, 0), (-1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 0, 1)))


def _bone_meshes(arm, bone):
    """Meshes of a rig whose vertices mostly follow one bone (by their strongest weight)."""
    out = []
    for o in [c for c in bpy.data.objects if c.type == "MESH" and c.parent == arm]:
        vg = o.vertex_groups.get(bone)
        if vg is None or not len(o.data.vertices):
            continue
        hits = 0
        for v in o.data.vertices:
            if v.groups and max(v.groups, key=lambda g: g.weight).group == vg.index:
                hits += 1
        if hits > 0.9 * len(o.data.vertices):
            out.append(o)
    return out


def tidy_weapon(context, weapon, frames):
    """Fixes for the game's weapon rigs once posed:
    - the drum's visible rounds (j_drum_links) are not parented to the magazine, so they stay in
      the air when a reload pulls the magazine out: make them follow j_mag1;
    - the spare magazine (j_mag2) waits about 1.5 m under the weapon when not in use: hide it on
      the frames where it is far from the gun."""
    pb = weapon.pose.bones
    if "j_drum_links" in pb and "j_mag1" in pb and pb["j_drum_links"].parent != pb["j_mag1"]:
        view = context.view_layer
        prev = view.objects.active
        view.objects.active = weapon
        try:
            bpy.ops.object.mode_set(mode="EDIT")
            eb = weapon.data.edit_bones
            eb["j_drum_links"].use_connect = False
            eb["j_drum_links"].parent = eb["j_mag1"]
            bpy.ops.object.mode_set(mode="OBJECT")
        except RuntimeError:
            pass
        finally:
            view.objects.active = prev
    if "j_mag2" not in pb:
        return
    spare = _bone_meshes(weapon, "j_mag2")
    if not spare:
        return
    sc = context.scene
    root = pb["j_gun"] if "j_gun" in pb else next(p for p in pb if p.parent is None)
    keep = sc.frame_current
    for f in sorted(set(int(x) for x in frames)) or [sc.frame_start]:
        sc.frame_set(f)
        far = (pb["j_mag2"].head - root.head).length * weapon.matrix_world.to_scale()[0] > 0.6   # meters
        for o in spare:
            o.hide_render = o.hide_viewport = far
            o.keyframe_insert("hide_render", frame=f)
            o.keyframe_insert("hide_viewport", frame=f)
    sc.frame_set(keep)


def build_scene(context, anim_path, lens=21.5, pitch=0.0, yaw=0.0, offset=(0.0, 0.0, 0.0), roll=0.0, ads=False):
    arms, weapon = find_rigs(context)
    if arms is None:
        raise RuntimeError("Import first-person arms first (an armature with tag_view)")
    anim_path = anim_for_weapon(anim_path, weapon)
    anim, rate = read_anim(anim_path)
    sc = context.scene

    root = bpy.data.objects.get(ROOT_NAME)
    if root is None:
        root = bpy.data.objects.new(ROOT_NAME, None)
    if root.name not in sc.objects:                 # a second scene (new build in an open Blender)
        sc.collection.objects.link(root)
    root.scale = (0.01, 0.01, 0.01)          # centimeters -> meters
    shader.set_skin_scale(arms.children_recursive, 0.01)
    arms.parent, arms.matrix_parent_inverse = root, Matrix()
    arms.location, arms.rotation_euler = (0, 0, 0), (0, 0, 0)

    arm_anim, hand_pose = fit_left_hand(arms, weapon, anim, anim_path)
    n = apply_anim(arms, arm_anim, rate, name=os.path.splitext(os.path.basename(anim_path))[0])
    frames = [f for c in anim.values() for k in c.values() for f in k[1]]
    sc.frame_start, sc.frame_end = 1, 1 + int(max(frames or [0]))
    sc.render.fps = int(round(rate))
    sc.frame_set(1)
    context.view_layer.update()

    settled = {}
    hand = "j_gun" if "j_gun" in arms.pose.bones else "tag_weapon_right"
    if weapon is not None and hand in arms.pose.bones:
        wroot = next(b for b in weapon.data.bones if b.parent is None)
        apply_anim(weapon, anim, rate, skip={wroot.name}, name="FAE Weapon Pose")   # bolt, mag, trigger...
        world = arms.matrix_world @ arms.pose.bones[hand].matrix @ wroot.matrix_local.inverted()
        _parent_to_bone(weapon, arms, hand, world)
        tidy_weapon(context, weapon, [1 + int(f) for f in frames] or [1])
        if len(set(frames)) <= 2 and not hand_pose:   # still pose with no game hand pose: push the hand out
            settled = settle_hands(context, arms, weapon)

    view = "tag_view" if "tag_view" in arms.pose.bones else "tag_camera"
    cam = bpy.data.objects.get("FAE FPP Camera")
    if cam is None:
        cam = bpy.data.objects.new("FAE FPP Camera", bpy.data.cameras.new("FAE FPP Camera"))
        sc.collection.objects.link(cam)
    cam.data.lens = lens
    cam.data.clip_start, cam.data.clip_end = 0.005, 200.0
    sight = "tag_sight_on"
    if ads and weapon is not None and sight in weapon.pose.bones:
        # aiming: the game lines the weapon's sight up with the eye. tag_sight_on sits a little under
        # the iron sight line, so the eye goes 12 cm behind it and 2.2 cm up (rear aperture centered)
        eye = weapon.matrix_world @ weapon.pose.bones[sight].matrix
        cam.data.lens = lens * 1.2
        if tuple(offset) == (0.0, 0.0, 0.0):
            offset = (-12.0, 0.0, 2.2)
        loc, rot, _ = (eye @ Matrix.Translation(Vector(offset)) @ _CAM_FROM_VIEW).decompose()
        _parent_to_bone(cam, weapon, sight, Matrix.LocRotScale(loc, rot, None))
    else:
        eye = arms.matrix_world @ arms.pose.bones[view].matrix
        # On the eye with an 80 degree field of view (21.5 mm) it looks like the game. offset (cm:
        # forward, left, up), pitch, yaw and roll move it from there for other framings.
        tilt = (Matrix.Rotation(math.radians(yaw), 4, "Z") @ Matrix.Rotation(math.radians(-pitch), 4, "Y")
                @ Matrix.Rotation(math.radians(roll), 4, "X"))
        loc, rot, _ = (eye @ Matrix.Translation(Vector(offset)) @ tilt @ _CAM_FROM_VIEW).decompose()
        _parent_to_bone(cam, arms, view, Matrix.LocRotScale(loc, rot, None))
    sc.camera = cam

    context.view_layer.update()
    if weapon is not None:      # middle of the weapon's joints (the meshes' bounds ignore the pose)
        pts = [weapon.matrix_world @ b.head_local for b in weapon.data.bones]
        target = sum(pts, Vector()) / len(pts)
    else:
        target = loc + rot @ Vector((0, 0, -0.4))
    _lights(context, target, loc, rot)
    sc.render.film_transparent = True
    sc.render.resolution_x, sc.render.resolution_y = 3840, 2160
    return {"bones": n, "weapon": weapon.name if weapon else None, "settled": settled,
            "hand_pose": os.path.basename(hand_pose) if hand_pose else None}


POSE_PREFIX = "fae-pose:"
POSES_DIR = os.path.join(os.path.dirname(__file__), "poses")


def list_poses():
    """[(id, name)] of the built-in still poses (arms + camera, any weapon goes in the right hand)."""
    out = []
    if os.path.isdir(POSES_DIR):
        for f in sorted(os.listdir(POSES_DIR)):
            if f.endswith(".json"):
                with open(os.path.join(POSES_DIR, f), encoding="utf-8") as fh:
                    out.append((f[:-5], json.load(fh).get("name", f[:-5])))
    return out


def _load_pose(pose_id):
    with open(os.path.join(POSES_DIR, pose_id + ".json"), encoding="utf-8") as fh:
        return json.load(fh)


def _mat(e):
    return Matrix.LocRotScale(Vector(e["loc"]), Quaternion(e["rot"]), None)     # rot is (w, x, y, z)


def _BODY_JOINT(name):
    return not ("_le" in name or "_ri" in name) or name.startswith("j_clavicle")


def apply_pose(arm_obj, pose):
    """Puts the arms in a saved pose: each joint gets the pose's rotation; joints keep their own
    rig's lengths (so other arm models fit), except the top joints, which take the pose's place."""
    bones = pose["bones"]
    act = bpy.data.actions.new("FAE " + pose.get("name", "Pose"))
    arm_obj.animation_data_create()
    arm_obj.animation_data.action = act
    posed = {}
    moved = 0

    def walk(b):
        nonlocal moved
        pb = arm_obj.pose.bones[b.name]
        parent = posed.get(b.parent.name) if b.parent else None
        parent_m = parent if parent is not None else (b.parent.matrix_local if b.parent else Matrix())
        chain = parent @ _rest_local(b) if parent is not None else b.matrix_local
        e = bones.get(b.name)
        if e is None:
            target = chain
        else:
            # the pose's turn of this joint away from its own rest, so arm models whose joints
            # point other ways at rest (MW4 rex_vm_arms vs viewhands_base_iw8) bend the same
            rot = Quaternion(e["rot"])
            if "rest" in e and _BODY_JOINT(b.name):     # fingers/arms: rest poses differ between rigs
                rot = rot @ Quaternion(e["rest"]).inverted() @ b.matrix_local.to_quaternion()
            if parent is None or _BODY_JOINT(b.name):
                target = Matrix.LocRotScale(Vector(e["loc"]), rot, None)    # torso, spine, clavicles
            else:                       # arm, hand, fingers: this rig's lengths
                target = Matrix.LocRotScale(chain.to_translation(), rot, None)
        posed[b.name] = target
        basis = _rest_local(b).inverted() @ parent_m.inverted() @ target if b.parent else b.matrix_local.inverted() @ target
        pb.rotation_mode = "QUATERNION"
        b_loc, b_rot, _ = basis.decompose()
        pb.location, pb.rotation_quaternion = b_loc, b_rot
        pb.keyframe_insert("location", frame=1, group=pb.name)
        pb.keyframe_insert("rotation_quaternion", frame=1, group=pb.name)
        moved += 1
        for c in b.children:
            walk(c)

    for b in arm_obj.data.bones:
        if b.parent is None:
            walk(b)
    return moved, posed


def build_pose_scene(context, pose_id):
    """Like build_scene, with a saved still pose instead of an animation: the weapon goes in the
    right hand where the pose holds its grip, and the camera is the pose's own."""
    arms, weapon = find_rigs(context)
    if arms is None:
        raise RuntimeError("Import first-person arms first (an armature with tag_view)")
    pose = _load_pose(pose_id)
    sc = context.scene
    root = bpy.data.objects.get(ROOT_NAME)
    if root is None:
        root = bpy.data.objects.new(ROOT_NAME, None)
    if root.name not in sc.objects:                 # a second scene (new build in an open Blender)
        sc.collection.objects.link(root)
    root.scale = (0.01, 0.01, 0.01)
    shader.set_skin_scale(arms.children_recursive, 0.01)
    arms.parent, arms.matrix_parent_inverse = root, Matrix()
    arms.location, arms.rotation_euler = (0, 0, 0), (0, 0, 0)
    n, posed = apply_pose(arms, pose)
    sc.frame_start = sc.frame_end = 1
    sc.frame_set(1)
    context.view_layer.update()

    hand = "j_wrist_ri" if "j_wrist_ri" in arms.pose.bones else None
    arms_frame = arms.matrix_world.copy()           # where the camera is framed from
    if weapon is not None and hand:
        wroot = next(b for b in weapon.data.bones if b.parent is None)
        # the grip relative to the right hand in the saved pose, carried over to this rig's hand
        grip, frame = _mat(pose["gun"]), Matrix()
        if hand in pose["bones"]:        # the hand in the saved rig's axes (other arm models turn theirs)
            wrist = pose["bones"][hand]
            grip = _mat(wrist).inverted() @ grip
            frame = Matrix.LocRotScale(arms.pose.bones[hand].matrix.to_translation(), Quaternion(wrist["rot"]), None)
        trig = weapon.data.bones.get("j_trigger")
        if trig is not None and "trigger" in pose:  # the trigger where the saved weapon had it, so
            here = (wroot.matrix_local.inverted() @ trig.matrix_local).to_translation()   # the finger reaches it
            grip = grip @ Matrix.Translation(Vector(pose["trigger"]) - here)
        world = arms.matrix_world @ frame @ grip @ wroot.matrix_local.inverted()
        _parent_to_bone(weapon, arms, hand, world)
        tidy_weapon(context, weapon, [1])
        settle_hands(context, arms, weapon)
        before = weapon.matrix_world.copy()
        turned = fit_grip(context, arms, weapon) != (0.0, 0.0)
        settle_grip(context, arms, weapon)
        if turned:
            # the weapon keeps its framing: the arms turn around it instead (the camera stays put below)
            move = weapon.matrix_world @ before.inverted()
            root.matrix_world = move.inverted() @ root.matrix_world
            context.view_layer.update()
        relax_fingers(context, arms, weapon, "ri")
        close_fingers(context, arms, weapon, "ri")
        if turned:
            place_index(context, arms, weapon)

    cam = bpy.data.objects.get("FAE FPP Camera")
    if cam is None:
        cam = bpy.data.objects.new("FAE FPP Camera", bpy.data.cameras.new("FAE FPP Camera"))
        sc.collection.objects.link(cam)
    c = pose["camera"]
    cam.data.lens = c.get("lens", 21.0)
    cam.data.clip_start, cam.data.clip_end = 0.005, 200.0
    cam.parent = arms
    cam.parent_type = "OBJECT"
    cam.matrix_parent_inverse = Matrix()
    shift = Matrix()
    if hand and hand in pose["bones"]:   # arm models with other lengths: keep the hand where it was framed
        shift = Matrix.Translation(arms.pose.bones[hand].matrix.to_translation() - Vector(pose["bones"][hand]["loc"]))
    cam.matrix_world = arms_frame @ shift @ _mat(c)
    cam.scale = (100.0, 100.0, 100.0)       # undo the arms' cm scale so the camera stays unscaled
    sc.camera = cam
    context.view_layer.update()
    loc, rot, _ = cam.matrix_world.decompose()
    if weapon is not None:
        pts = [weapon.matrix_world @ b.head_local for b in weapon.data.bones]
        target = sum(pts, Vector()) / len(pts)
    else:
        target = loc + rot @ Vector((0, 0, -0.4))
    _lights(context, target, loc, rot)
    sc.render.film_transparent = True
    sc.render.resolution_x, sc.render.resolution_y = 3840, 2160
    return {"bones": n, "weapon": weapon.name if weapon else None, "pose": pose.get("name"),
            "shift": (c.get("shift_x", 0.0), c.get("shift_y", 0.0))}


def _lights(context, target, cam_loc, cam_rot, scale=1.0):
    """Key (20 W), rim (30 W, the white edge) and fill (5 W) area lights aimed at the weapon.
    scale spreads them for bigger subjects (a whole character), keeping the same light on it."""
    col = bpy.data.collections.get("FAE FPP Lights")
    if col is None:
        col = bpy.data.collections.new("FAE FPP Lights")
    if col.name not in context.scene.collection.children:   # a new scene (render series) needs it too
        context.scene.collection.children.link(col)
    aim = bpy.data.objects.get("FAE Light Target")
    if aim is None:
        aim = bpy.data.objects.new("FAE Light Target", None)
        col.objects.link(aim)
    aim.location = target
    context.view_layer.update()
    right, up, fwd = cam_rot @ Vector((1, 0, 0)), cam_rot @ Vector((0, 1, 0)), cam_rot @ Vector((0, 0, -1))
    for name, watts, size, offset in (("Key", 20.0, 0.25, right * 0.35 + up * 0.30 - fwd * 0.05),
                                      ("Rim", 30.0, 0.15, -right * 0.30 + up * 0.15 + fwd * 0.45),
                                      ("Fill", 5.0, 0.40, -right * 0.40 - up * 0.05 - fwd * 0.10)):
        obj = bpy.data.objects.get("FAE " + name)
        if obj is None:
            data = bpy.data.lights.new("FAE " + name, "AREA")
            obj = bpy.data.objects.new("FAE " + name, data)
            col.objects.link(obj)
        obj.data.energy, obj.data.shape, obj.data.size = watts * scale * scale, "DISK", size * scale
        obj.location = target + offset * scale
        con = obj.constraints.get("FAE Aim") or obj.constraints.new("TRACK_TO")
        con.name, con.target = "FAE Aim", aim
        con.track_axis, con.up_axis = "TRACK_NEGATIVE_Z", "UP_Y"


def default_anim_dir(context):
    """exported_files/<game>/animations, found next to an imported model's folder."""
    for col in bpy.data.collections:
        p = col.get("fae_cast_path")
        while p and os.path.dirname(p) != p:
            p = os.path.dirname(p)
            cand = os.path.join(p, "animations")
            if os.path.isdir(cand):
                return cand
    return ""
